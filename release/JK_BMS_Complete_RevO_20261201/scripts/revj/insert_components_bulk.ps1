param([Parameter(Mandatory=$true)][string]$PlanPath)
$ErrorActionPreference = 'Stop'
$plan = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
$target = [IO.Path]::GetFullPath($plan.targetDocument)
$root = [IO.Path]::GetFullPath($plan.projectRoot).TrimEnd('\')
if ($target -notlike '*\adom-solidworks-bridge\exports\scratch\*.SLDASM') { throw 'Target must be the task-created scratch assembly' }
$ownerFile = Join-Path $env:LOCALAPPDATA 'adom-solidworks-bridge\owned-docs.json'
$owners = Get-Content -LiteralPath $ownerFile -Raw | ConvertFrom-Json
if (-not ($owners.documents | Where-Object { $_.path -and [IO.Path]::GetFullPath($_.path) -eq $target })) { throw 'Target is not registered as created by the bridge' }
$names = [string[]]@($plan.components | ForEach-Object {
    $p = [IO.Path]::GetFullPath($_.filePath)
    if (-not $p.StartsWith($root + '\05_SOLIDWORKS\Parts\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Source is outside project Parts' }
    if ([IO.Path]::GetExtension($p) -ne '.SLDPRT') { throw 'Only native part sources are accepted' }
    if ((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -ne $_.sha256) { throw "Source hash mismatch: $p" }
    $p
})
if ($names.Count -ne 75) { throw 'The plan must contain exactly 75 verified components' }
$offsets = [double[]]@($plan.components | ForEach-Object { foreach($v in $_.translation_mm) { [double]$v / 1000.0 } })
$interop = 'C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist\SolidWorks.Interop.sldworks.dll'
[Reflection.Assembly]::LoadFrom($interop) | Out-Null
$code = @'
using System;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
public class JKBulkRow {
 public string Name; public string File; public bool Fixed; public double[] Transform;
}
public class JKBulkResult {
 public int Count; public int FixedCount; public double TransformMaxError; public double GlassTransparency = -1; public JKBulkRow[] Components;
}
public static class JKBulkInsert {
 [DllImport("ole32.dll",CharSet=CharSet.Unicode)] static extern int CLSIDFromProgID(string name,out Guid clsid);
 [DllImport("oleaut32.dll")] static extern int GetActiveObject(ref Guid clsid,IntPtr reserved,[MarshalAs(UnmanagedType.IUnknown)] out object obj);
 public static JKBulkResult Run(string target,string[] files,double[] offsets) {
  IModelDoc2 doc=(IModelDoc2)Marshal.BindToMoniker(target);
  if(doc==null || !String.Equals(doc.GetPathName(),target,StringComparison.OrdinalIgnoreCase) || doc.GetType()!=2)throw new Exception("Exact task assembly is not open");
  IAssemblyDoc asm=(IAssemblyDoc)doc;
  var existing=new System.Collections.Generic.HashSet<string>(StringComparer.OrdinalIgnoreCase);
  Array before=(Array)asm.GetComponents(false);
  if(before!=null)foreach(object o in before){string f=((IComponent2)o).GetPathName();if(Array.FindIndex(files,x=>String.Equals(x,f,StringComparison.OrdinalIgnoreCase))<0||!existing.Add(f))throw new Exception("Unexpected or duplicate existing component");}
  var missing=new System.Collections.Generic.List<string>();var tx=new System.Collections.Generic.List<double>();var coords=new System.Collections.Generic.List<string>();
  for(int n=0;n<files.Length;n++)if(!existing.Contains(files[n])){missing.Add(files[n]);coords.Add("");double[] t=new double[16];t[0]=t[4]=t[8]=t[12]=1;t[9]=offsets[n*3];t[10]=offsets[n*3+1];t[11]=offsets[n*3+2];tx.AddRange(t);}
  if(missing.Count>0)asm.AddComponents3(missing.ToArray(),tx.ToArray(),coords.ToArray());
  Array components=(Array)asm.GetComponents(false);
  int count=asm.GetComponentCount(false);
  if(components==null || count!=files.Length || components.Length!=files.Length) throw new Exception("Inserted count differs from plan; inspect before any retry");
  var result=new JKBulkResult{Count=count,Components=new JKBulkRow[count]}; int k=0;
  foreach(object entry in components){
   IComponent2 comp=(IComponent2)entry;
   int plannedIndex=Array.FindIndex(files,f=>String.Equals(f,comp.GetPathName(),StringComparison.OrdinalIgnoreCase));if(plannedIndex<0)throw new Exception("Unexpected source");
   doc.ClearSelection2(true);
   if(comp.IsFixed() && comp.Select4(false,null,false))asm.UnfixComponent();
   IMathTransform desired=(IMathTransform)comp.Transform2;double[] planned=new double[16];planned[0]=planned[4]=planned[8]=planned[12]=1;planned[9]=offsets[plannedIndex*3];planned[10]=offsets[plannedIndex*3+1];planned[11]=offsets[plannedIndex*3+2];desired.ArrayData=planned;comp.Transform2=(MathTransform)desired;
   doc.ClearSelection2(true);if(comp.Select4(false,null,false))asm.FixComponent();
   bool isFixed=comp.IsFixed();if(isFixed)result.FixedCount++;
   if(System.IO.Path.GetFileName(comp.GetPathName()).StartsWith("P49_30_Protective_glass_",StringComparison.OrdinalIgnoreCase)) {
    comp.MaterialPropertyValues = new double[]{0.58,0.84,0.91,0.4,0.8,0.5,0.7,0.8,0};
    Array appearance=(Array)comp.MaterialPropertyValues;
    if(appearance==null || appearance.Length!=9)throw new Exception("Glass appearance readback failed");
    result.GlassTransparency=Convert.ToDouble(appearance.GetValue(7));
   }
   IMathTransform mt=(IMathTransform)comp.Transform2;Array rawTransform=(Array)mt.ArrayData;double[] tr=new double[16];
   int pindex=Array.FindIndex(files,f=>String.Equals(f,comp.GetPathName(),StringComparison.OrdinalIgnoreCase));if(pindex<0)throw new Exception("Unexpected component file");
   for(int j=0;j<16;j++){tr[j]=Convert.ToDouble(rawTransform.GetValue(j));double expected=(j>=9&&j<=11)?offsets[pindex*3+j-9]:((j==0||j==4||j==8||j==12)?1:0);result.TransformMaxError=Math.Max(result.TransformMaxError,Math.Abs(tr[j]-expected));}
   result.Components[k++]=new JKBulkRow{Name=comp.Name2,File=comp.GetPathName(),Fixed=isFixed,Transform=tr};
  }
  doc.ClearSelection2(true);
  if(Math.Abs(result.GlassTransparency-0.8)>1e-6)throw new Exception("Glass transparency differs from plan");
  doc.GraphicsRedraw2();
  if(result.TransformMaxError>1e-9)throw new Exception("Component transforms differ from the mounting plan");
  return result;
 }
}
'@
Add-Type -TypeDefinition $code -ReferencedAssemblies $interop
$result = [JKBulkInsert]::Run($target,$names,$offsets)
$result | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath $plan.resultPath -Encoding UTF8
$result | Select-Object Count,FixedCount,TransformMaxError | ConvertTo-Json -Compress

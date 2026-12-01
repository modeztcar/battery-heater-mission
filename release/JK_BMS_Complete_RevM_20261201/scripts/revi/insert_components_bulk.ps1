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
if ($names.Count -ne 65) { throw 'The plan must contain exactly 65 verified components' }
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
 public static JKBulkResult Run(string target,string[] files) {
  Guid id; Marshal.ThrowExceptionForHR(CLSIDFromProgID("SldWorks.Application",out id));
  object raw; Marshal.ThrowExceptionForHR(GetActiveObject(ref id,IntPtr.Zero,out raw));
  ISldWorks app=(ISldWorks)raw;
  IModelDoc2 doc=(IModelDoc2)app.GetOpenDocumentByName(target);
  if(doc==null || !String.Equals(doc.GetPathName(),target,StringComparison.OrdinalIgnoreCase) || doc.GetType()!=2) throw new Exception("Exact target assembly is not open");
  IModelDoc2 active=(IModelDoc2)app.IActiveDoc2;
  if(active==null || !String.Equals(active.GetPathName(),target,StringComparison.OrdinalIgnoreCase)) throw new Exception("Task assembly must be active inside SOLIDWORKS");
  IAssemblyDoc asm=(IAssemblyDoc)doc;
  if(asm.GetComponentCount(false)!=0) throw new Exception("Target is not empty; refusing duplicate insertion");
  double[] transforms=new double[files.Length*16]; string[] coords=new string[files.Length];
  for(int n=0;n<files.Length;n++){int o=n*16;transforms[o]=1;transforms[o+4]=1;transforms[o+8]=1;transforms[o+12]=1;coords[n]="";}
  asm.AddComponents3(files,transforms,coords);
  Array components=(Array)asm.GetComponents(false);
  int count=asm.GetComponentCount(false);
  if(components==null || count!=files.Length || components.Length!=files.Length) throw new Exception("Inserted count differs from plan; inspect before any retry");
  var result=new JKBulkResult{Count=count,Components=new JKBulkRow[count]}; int k=0;
  foreach(object entry in components){
   IComponent2 comp=(IComponent2)entry;
   doc.ClearSelection2(true);
   if(!comp.IsFixed() && comp.Select4(false,null,false)) asm.FixComponent();
   bool isFixed=comp.IsFixed();if(isFixed)result.FixedCount++;
   if(System.IO.Path.GetFileName(comp.GetPathName()).StartsWith("P49_30_Protective_glass_",StringComparison.OrdinalIgnoreCase)) {
    comp.MaterialPropertyValues = new double[]{0.58,0.84,0.91,0.4,0.8,0.5,0.7,0.8,0};
    Array appearance=(Array)comp.MaterialPropertyValues;
    if(appearance==null || appearance.Length!=9)throw new Exception("Glass appearance readback failed");
    result.GlassTransparency=Convert.ToDouble(appearance.GetValue(7));
   }
   IMathTransform mt=(IMathTransform)comp.Transform2;Array rawTransform=(Array)mt.ArrayData;double[] tr=new double[16];
   for(int j=0;j<16;j++){tr[j]=Convert.ToDouble(rawTransform.GetValue(j));double expected=(j==0||j==4||j==8||j==12)?1:0;result.TransformMaxError=Math.Max(result.TransformMaxError,Math.Abs(tr[j]-expected));}
   result.Components[k++]=new JKBulkRow{Name=comp.Name2,File=comp.GetPathName(),Fixed=isFixed,Transform=tr};
  }
  doc.ClearSelection2(true);
  if(Math.Abs(result.GlassTransparency-0.8)>1e-6)throw new Exception("Glass transparency differs from plan");
  doc.GraphicsRedraw2();
  if(result.TransformMaxError>1e-9)throw new Exception("Component transforms differ from identity");
  return result;
 }
}
'@
Add-Type -TypeDefinition $code -ReferencedAssemblies $interop
$result = [JKBulkInsert]::Run($target,$names)
$result | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath $plan.resultPath -Encoding UTF8
$result | Select-Object Count,FixedCount,TransformMaxError | ConvertTo-Json -Compress

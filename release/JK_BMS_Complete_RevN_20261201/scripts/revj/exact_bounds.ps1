param([Parameter(Mandatory=$true)][string]$PlanPath)
$ErrorActionPreference='Stop'
$plan=Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8|ConvertFrom-Json
$target=[IO.Path]::GetFullPath($plan.targetDocument)
if($target -notlike '*\adom-solidworks-bridge\exports\RevJ_UpperMount_20261201\JK_BMS_RevJ_Wired.SLDASM'){throw 'Unexpected task assembly'}
$interop='C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist\SolidWorks.Interop.sldworks.dll'
[Reflection.Assembly]::LoadFrom($interop)|Out-Null
$code=@'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
public class JKExactRow {public string File;public int Bodies;public double[] Bounds;public double VolumeMm3;public double[] TranslationMm;}
public static class JKExact {
 [DllImport("ole32.dll",CharSet=CharSet.Unicode)]static extern int CLSIDFromProgID(string n,out Guid c);
 [DllImport("oleaut32.dll")]static extern int GetActiveObject(ref Guid c,IntPtr r,[MarshalAs(UnmanagedType.IUnknown)]out object o);
 public static JKExactRow[] Run(string target,string[] wanted){
  IModelDoc2 doc=(IModelDoc2)Marshal.BindToMoniker(target);if(doc==null||!String.Equals(doc.GetPathName(),target,StringComparison.OrdinalIgnoreCase)||doc.GetType()!=2)throw new Exception("Task assembly not open");
  var result=new List<JKExactRow>();var names=new HashSet<string>(wanted,StringComparer.OrdinalIgnoreCase);
  foreach(object item in (Array)((IAssemblyDoc)doc).GetComponents(false)){
   IComponent2 c=(IComponent2)item;string file=c.GetPathName();if(!names.Contains(System.IO.Path.GetFileName(file)))continue;
   IModelDoc2 pd=(IModelDoc2)c.GetModelDoc2();if(pd==null||pd.GetType()!=1)throw new Exception("Part is unresolved");
   Array bodies=(Array)((IPartDoc)pd).GetBodies2(0,false);double[] bb={double.PositiveInfinity,double.PositiveInfinity,double.PositiveInfinity,double.NegativeInfinity,double.NegativeInfinity,double.NegativeInfinity};
   double volume=0; foreach(object o in bodies){IBody2 b=(IBody2)o;Array mass=(Array)b.GetMassProperties(1.0);volume+=Convert.ToDouble(mass.GetValue(3))*1e9;for(int axis=0;axis<3;axis++)for(int side=0;side<2;side++){
    double[] dir={0,0,0};dir[axis]=side==0?-1:1;double x,y,z;if(!b.GetExtremePoint(dir[0],dir[1],dir[2],out x,out y,out z))throw new Exception("Extreme point failed");double val=(axis==0?x:axis==1?y:z)*1000;int k=axis+3*side;bb[k]=side==0?Math.Min(bb[k],val):Math.Max(bb[k],val);
   }}Array tr=(Array)((IMathTransform)c.Transform2).ArrayData;double[] offset={Convert.ToDouble(tr.GetValue(9))*1000,Convert.ToDouble(tr.GetValue(10))*1000,Convert.ToDouble(tr.GetValue(11))*1000};for(int k=0;k<6;k++)bb[k]+=offset[k%3];result.Add(new JKExactRow{File=file,Bodies=bodies.Length,Bounds=bb,VolumeMm3=volume,TranslationMm=offset});
  }if(result.Count!=wanted.Length)throw new Exception("Expected component set not found");return result.ToArray();
 }
}
'@
Add-Type -TypeDefinition $code -ReferencedAssemblies $interop
$result=[JKExact]::Run($target,[string[]]@($plan.files))
$result|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $plan.resultPath -Encoding UTF8
Write-Output "EXACT_BOUNDS_READ $($result.Count)"

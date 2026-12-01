param([Parameter(Mandatory=$true)][string]$PlanPath)
$ErrorActionPreference='Stop'
$plan=Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
$target=[IO.Path]::GetFullPath($plan.targetDocument)
$folder=[IO.Path]::GetFullPath($plan.outputFolder)
$expected=[IO.Path]::GetFullPath((Join-Path $plan.projectRoot '05_SOLIDWORKS\Assembly\PackAndGo'))
if ($folder -ne $expected) { throw 'Unexpected destination' }
if ((Test-Path -LiteralPath $folder) -and (Get-ChildItem -LiteralPath $folder -Force)) { throw 'Destination must be empty' }
$owners=Get-Content -LiteralPath (Join-Path $env:LOCALAPPDATA 'adom-solidworks-bridge\owned-docs.json') -Raw | ConvertFrom-Json
if (-not ($owners.documents | Where-Object { $_.path -and [IO.Path]::GetFullPath($_.path) -eq $target })) { throw 'The bridge does not own the target document' }
$interop='C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist\SolidWorks.Interop.sldworks.dll'
[Reflection.Assembly]::LoadFrom($interop) | Out-Null
$code=@'
using System;
using System.IO;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
public class JKPackResult { public int Documents; public string[] Sources; public string[] Destinations; public int[] Statuses; }
public static class JKPack {
 [DllImport("ole32.dll",CharSet=CharSet.Unicode)] static extern int CLSIDFromProgID(string name,out Guid clsid);
 [DllImport("oleaut32.dll")] static extern int GetActiveObject(ref Guid clsid,IntPtr reserved,[MarshalAs(UnmanagedType.IUnknown)] out object obj);
 public static JKPackResult Run(string target,string folder) {
  Guid id;Marshal.ThrowExceptionForHR(CLSIDFromProgID("SldWorks.Application",out id));object raw;Marshal.ThrowExceptionForHR(GetActiveObject(ref id,IntPtr.Zero,out raw));
  ISldWorks app=(ISldWorks)raw;IModelDoc2 doc=(IModelDoc2)app.GetOpenDocumentByName(target);
  if(doc==null || doc.GetType()!=2 || !String.Equals(doc.GetPathName(),target,StringComparison.OrdinalIgnoreCase)) throw new Exception("Exact task assembly is not open");
  IModelDocExtension ext=(IModelDocExtension)doc.Extension;
  PackAndGo pack=(PackAndGo)ext.GetPackAndGo();object originals;
  if(!pack.GetDocumentNames(out originals))throw new Exception("Could not list Pack and Go dependencies");
  Array src=(Array)originals;if(src.Length<1 || src.Length>200)throw new Exception("Unexpected dependency count: "+src.Length);
  pack.IncludeDrawings=false;pack.FlattenToSingleFolder=true;
  Directory.CreateDirectory(folder);
  if(!pack.SetSaveToName(true,folder))throw new Exception("Pack and Go destination was refused");
  object destinations,documentStatus;pack.GetDocumentSaveToNames(out destinations,out documentStatus);
  Array dst=(Array)destinations;Array statuses=(Array)ext.SavePackAndGo(pack);
  if(statuses==null || statuses.Length!=src.Length)throw new Exception("Unexpected Pack and Go status count");
  var r=new JKPackResult{Documents=src.Length,Sources=new string[src.Length],Destinations=new string[src.Length],Statuses=new int[src.Length]};
  for(int i=0;i<src.Length;i++){r.Sources[i]=Convert.ToString(src.GetValue(i));r.Destinations[i]=Convert.ToString(dst.GetValue(i));r.Statuses[i]=Convert.ToInt32(statuses.GetValue(i));if(r.Statuses[i]!=0)throw new Exception("Pack and Go did not save every file");}
  return r;
 }
}
'@
Add-Type -TypeDefinition $code -ReferencedAssemblies $interop
$result=[JKPack]::Run($target,$folder)
$result | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $plan.resultPath -Encoding UTF8
$result | Select-Object Documents,Statuses | ConvertTo-Json -Compress

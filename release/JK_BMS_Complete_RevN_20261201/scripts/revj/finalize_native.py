from pathlib import Path
import json,csv,hashlib
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevJ';N=V/'native';Q=json.loads((V.parent/'solidworks_conversion_queue.json').read_text());bulk=json.loads((N/'bulk_insert_result.json').read_text(encoding='utf-8-sig'));bundle=json.loads((N/'step_bundle_completion.json').read_text());reloc=json.loads((N/'relocation_acceptance.json').read_text());exact=json.loads((N/'exact_geometry_acceptance.json').read_text());mass=json.loads((N/'mass.json').read_text());design=json.loads((N/'design_info.json').read_text());rebuild=json.loads((N/'rebuild.json').read_text());state=json.loads((N/'conversion_progress.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert bulk['Count']==bulk['FixedCount']==75 and bulk['TransformMaxError']<1e-9
assert bundle['status']==reloc['status']==exact['status']=='PASS' and bundle['bundleFiles']==151
assert design['components']==75 and design['featureErrors']==rebuild['errorCount']==0 and not design['needsRebuild']
assert len(Q)==107 and len(state)==36 and sum(q['assembly'] for q in Q)==75
for q in Q:
 if q['name'] in state:assert sha(R/q['native'])==state[q['name']]['sha256']
path='05_SOLIDWORKS/Assembly/PackAndGo/JK_BMS_RevJ_UpperMount.SLDASM';delta=abs(exact['nativeVolumeSumMm3']-mass['volumeMm3']);assert delta<.25
report=dict(status='PASS',assembly=path,assemblySha256=sha(R/path),components=75,fixedComponents=75,placedParts=63,cableHarnesses=12,sourceNativeParts=107,updatedNativeParts=36,packAndGoFiles=151,nativePartFiles=75,stepReferenceFiles=75,rebuildErrors=0,featureErrorsAfterSave=0,transformMaxError=bulk['TransformMaxError'],nativeGeometryReadback=exact['status'],nativeVolumeMm3=mass['volumeMm3'],assemblyVsNativeBodySumDifferenceMm3=delta,relocationTest=reloc,physicalFitAndBenchTests='not_performed',nativeModelNote='Imported solid bodies, fixed-position assembly; original user feature tree preserved separately')
(N/'completion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));(R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
with (N/'assembly_component_map.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['ID','Native','X mm','Y mm','Z mm','Fixed'])
 for q in Q:
  if q['assembly']:w.writerow([q['name'],q['native'],*q.get('assembly_translation_mm',[0,0,0]),True])
print('NATIVE_FINALIZED',75,36,151,flush=True)

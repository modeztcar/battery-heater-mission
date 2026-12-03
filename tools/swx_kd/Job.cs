// Job interpreter: one command per line, tab separated. Sheet coordinates are millimetres.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

public static class Job
{
    static SldWorks sw;
    static Action<string> L;
    static ModelDoc2 model;      // current model (part or assembly)
    static string modelPath;
    static DrawingDoc drw;       // current drawing
    static ModelDoc2 drwDoc;
    static Dictionary<string, View> views = new Dictionary<string, View>();
    static double M(string s) { return double.Parse(s, System.Globalization.CultureInfo.InvariantCulture) / 1000.0; }
    static double D(string s) { return double.Parse(s, System.Globalization.CultureInfo.InvariantCulture); }


    public static List<ModelDoc2> mine = new List<ModelDoc2>();
    static void Track(ModelDoc2 d) { if (d != null && !mine.Contains(d)) mine.Add(d); }
    public static void CloseMine()
    {
        foreach (var d in mine) { try { sw.CloseDoc(d.GetTitle()); } catch { } }
        mine.Clear(); model = null; drw = null; drwDoc = null;
    }
    static bool noIso = false;
    static MathUtility mu;
    static double[] ToSheet(View v, double[] p)
    {
        if (mu == null) mu = (MathUtility)sw.GetMathUtility();
        var mp = (MathPoint)mu.CreatePoint(p);
        mp = (MathPoint)mp.MultiplyTransform(v.ModelToViewTransform);
        return (double[])mp.ArrayData;
    }
    static double[] SheetToSketch(double[] p, MathTransform tf)
    {
        if (mu == null) mu = (MathUtility)sw.GetMathUtility();
        var mp = (MathPoint)mu.CreatePoint(p);
        mp = (MathPoint)mp.MultiplyTransform(tf);
        return (double[])mp.ArrayData;
    }
    static void PlaceText(DisplayDimension dd, double x, double y)
    {
        if (dd == null) return;
        var an = (Annotation)dd.GetAnnotation();
        var before = (double[])an.GetPosition();
        an.SetPosition2(x, y, 0);
        var after = (double[])an.GetPosition();
        L("  dimtext " + Fmt(before) + " -> " + Fmt(after));
    }
    static double[] Xf(double[] p, MathTransform ct, View v)
    {
        if (mu == null) mu = (MathUtility)sw.GetMathUtility();
        var mp = (MathPoint)mu.CreatePoint(p);
        if (ct != null) mp = (MathPoint)mp.MultiplyTransform(ct);
        mp = (MathPoint)mp.MultiplyTransform(v.ModelToViewTransform);
        return (double[])mp.ArrayData;
    }
    static double Dist(double[] a, double[] b) { return Math.Sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1])); }
    static string Fmt(double[] p) { return string.Join(",", p.Select(x => (x * 1000).ToString("0.0", System.Globalization.CultureInfo.InvariantCulture))); }

    // vertices with min x, max x, min y, max y in sheet coordinates
    static Tuple<Entity, double[]>[] Extremes(View v)
    {
        var list = new List<Tuple<Entity, double[]>>();
        var comps = v.GetVisibleComponents() as object[];
        if (comps == null || comps.Length == 0) comps = new object[] { null };
        foreach (var co in comps)
        {
            var comp = co as Component2;
            var ents = v.GetVisibleEntities2(comp, (int)swViewEntityType_e.swViewEntityType_Vertex) as object[];
            if (ents == null) continue;
            MathTransform ct = comp != null ? comp.Transform2 : null;
            foreach (var en in ents)
            {
                var vx = en as Vertex;
                if (vx == null) continue;
                var p = (double[])vx.GetPoint();
                if (mu == null) mu = (MathUtility)sw.GetMathUtility();
                var mp = (MathPoint)mu.CreatePoint(p);
                if (ct != null) mp = (MathPoint)mp.MultiplyTransform(ct);
                mp = (MathPoint)mp.MultiplyTransform(v.ModelToViewTransform);
                list.Add(Tuple.Create((Entity)en, (double[])mp.ArrayData));
            }
        }
        if (list.Count < 2) return null;
        return new[] {
            list.OrderBy(t => t.Item2[0]).First(), list.OrderBy(t => t.Item2[0]).Last(),
            list.OrderBy(t => t.Item2[1]).First(), list.OrderBy(t => t.Item2[1]).Last() };
    }

    public static void Run(SldWorks app, string[] lines, Action<string> log)
    {
        sw = app; L = log;
        int n = 0;
        foreach (var raw in lines)
        {
            n++;
            var line = raw.TrimEnd('\r');
            if (line.Trim().Length == 0 || line.StartsWith("#")) continue;
            var a = line.Split('\t');
            try { Exec(a); }
            catch (Exception e) { L("ERR line " + n + " [" + line + "]: " + e.Message); if (a[0] != "try") throw; }
        }
    }

    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
    class MEMSTAT { public uint len = 64; public uint load; public ulong totPhys, availPhys, totPage, availPage, totVirt, availVirt, availExt; }
    [System.Runtime.InteropServices.DllImport("kernel32.dll")] static extern bool GlobalMemoryStatusEx([System.Runtime.InteropServices.In, System.Runtime.InteropServices.Out] MEMSTAT m);
    public static long CommitAvailMb() { var m = new MEMSTAT(); GlobalMemoryStatusEx(m); return (long)(m.availPage >> 20); }
    public static long MinCommitMb = 1200;
    static readonly HashSet<string> heavy = new HashSet<string> { "open", "newasm", "add", "newdrw", "view", "proj", "msection", "importstep", "opendrw" };

    static void Exec(string[] a)
    {
        int e = 0, w = 0;
        if (heavy.Contains(a[0]))
        {
            long c = CommitAvailMb();
            if (c < MinCommitMb) throw new Exception("STOP: committed memory available " + c + " MB < " + MinCommitMb + " MB; nothing more is opened");
        }
        switch (a[0])
        {
            case "open":
            {
                modelPath = a[1];
                int type = modelPath.ToLower().EndsWith(".sldasm") ? (int)swDocumentTypes_e.swDocASSEMBLY : (int)swDocumentTypes_e.swDocPART;
                model = sw.OpenDoc6(modelPath, type, (int)swOpenDocOptions_e.swOpenDocOptions_Silent, "", ref e, ref w);
                Track(model);
                L("open " + Path.GetFileName(modelPath) + " -> " + (model != null) + " err " + e + " warn " + w);
                if (model == null) throw new Exception("open failed");
                break;
            }
            case "newasm":
            {
                string tpl = sw.GetUserPreferenceStringValue((int)swUserPreferenceStringValue_e.swDefaultTemplateAssembly);
                model = (ModelDoc2)sw.NewDocument(tpl, 0, 0, 0);
                modelPath = null;
                Track(model);
                L("newasm " + (model != null));
                break;
            }
            case "add":   // add <part path> <x mm> <y mm> <z mm>
            {
                var asm = (AssemblyDoc)model;
                var pre = (ModelDoc2)sw.GetOpenDocumentByName(a[1]);
                ModelDoc2 opened = null;
                if (pre == null)
                {
                    int tp = a[1].ToLower().EndsWith(".sldasm") ? (int)swDocumentTypes_e.swDocASSEMBLY : (int)swDocumentTypes_e.swDocPART;
                    opened = sw.OpenDoc6(a[1], tp, (int)swOpenDocOptions_e.swOpenDocOptions_Silent, "", ref e, ref w);
                    if (opened == null) throw new Exception("open for insert failed " + a[1] + " err " + e);
                    sw.ActivateDoc3(model.GetTitle(), false, 0, ref e);
                }
                var comp = asm.AddComponent5(a[1], (int)swAddComponentConfigOptions_e.swAddComponentConfigOptions_CurrentSelectedConfig, "", false, "", M(a[2]), M(a[3]), M(a[4]));
                if (comp == null) throw new Exception("AddComponent5 failed for " + a[1]);
                {   // AddComponent5 centres the component's box on x,y,z; place the component origin there instead
                    if (mu == null) mu = (MathUtility)sw.GetMathUtility();
                    var td = new double[] { 1, 0, 0, 0, 1, 0, 0, 0, 1, M(a[2]), M(a[3]), M(a[4]), 1, 0, 0, 0 };
                    comp.Transform2 = (MathTransform)mu.CreateTransform(td);
                }
                if (a.Length > 5 && a[5] != "")   // part number, description, material, weight written into the referenced model
                {
                    var md = (ModelDoc2)comp.GetModelDoc2();
                    var cfg = (Configuration)md.GetActiveConfiguration();
                    cfg.UseAlternateNameInBOM = true;
                    cfg.AlternateName = a[5];
                    var cpm = md.Extension.CustomPropertyManager[""];
                    cpm.Add3("PartNo", (int)swCustomInfoType_e.swCustomInfoText, a[5], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                    if (a.Length > 6 && a[6] != "") cpm.Add3("Description", (int)swCustomInfoType_e.swCustomInfoText, a[6], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                    if (a.Length > 7 && a[7] != "") cpm.Add3("Material", (int)swCustomInfoType_e.swCustomInfoText, a[7], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                    if (a.Length > 8 && a[8] != "") cpm.Add3("Weight", (int)swCustomInfoType_e.swCustomInfoText, a[8], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                    int e3 = 0, w3 = 0;
                    bool sv = md.Save3((int)swSaveAsOptions_e.swSaveAsOptions_Silent, ref e3, ref w3);
                    if (!sv) L("  props save failed " + Path.GetFileName(a[1]) + " err " + e3);
                }
                if (opened != null) sw.CloseDoc(opened.GetTitle());   // the component stays loaded in the assembly
                break;
            }
            case "fixall":
            {
                model.ClearSelection2(true);
                var comps = (object[])((AssemblyDoc)model).GetComponents(true);
                foreach (Component2 c in comps) c.Select4(true, null, false);
                ((AssemblyDoc)model).FixComponent();
                model.ClearSelection2(true);
                L("fixall " + comps.Length);
                break;
            }
            case "mprop":   // model custom property
                model.Extension.CustomPropertyManager[""].Add3(a[1], (int)swCustomInfoType_e.swCustomInfoText, a[2], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                break;
            case "savemodel":   // savemodel <path>
            {
                if (model.GetType() == (int)swDocumentTypes_e.swDocASSEMBLY)
                {
                    int nsaved = 0;
                    foreach (Component2 c in (object[])((AssemblyDoc)model).GetComponents(false))
                    {
                        var md = (ModelDoc2)c.GetModelDoc2();
                        if (md != null && md.GetSaveFlag()) { int e2 = 0, w2 = 0; if (md.Save3((int)swSaveAsOptions_e.swSaveAsOptions_Silent, ref e2, ref w2)) nsaved++; else L("  part save failed " + md.GetPathName() + " err " + e2); }
                    }
                    L("  referenced models saved " + nsaved);
                }
                bool ok = model.Extension.SaveAs3(a[1], 0, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, null, ref e, ref w);
                L("savemodel " + Path.GetFileName(a[1]) + " " + ok + " err " + e + " warn " + w);
                if (!ok) throw new Exception("save failed");
                modelPath = a[1];
                break;
            }
            case "addt":   // addt <part/asm path> <R 9 values row-major, p' = R p> <tx ty tz mm>: component with rotation
            {
                var asm = (AssemblyDoc)model;
                var pre = (ModelDoc2)sw.GetOpenDocumentByName(a[1]);
                ModelDoc2 opened = null;
                if (pre == null)
                {
                    int tp = a[1].ToLower().EndsWith(".sldasm") ? (int)swDocumentTypes_e.swDocASSEMBLY : (int)swDocumentTypes_e.swDocPART;
                    opened = sw.OpenDoc6(a[1], tp, (int)swOpenDocOptions_e.swOpenDocOptions_Silent, "", ref e, ref w);
                    if (opened == null) throw new Exception("open for insert failed " + a[1] + " err " + e);
                    sw.ActivateDoc3(model.GetTitle(), false, 0, ref e);
                }
                var comp = asm.AddComponent5(a[1], (int)swAddComponentConfigOptions_e.swAddComponentConfigOptions_CurrentSelectedConfig, "", false, "", 0, 0, 0);
                if (comp == null) throw new Exception("AddComponent5 failed for " + a[1]);
                if (mu == null) mu = (MathUtility)sw.GetMathUtility();
                var R = new double[9];
                for (int i = 0; i < 9; i++) R[i] = D(a[2 + i]);
                // SOLIDWORKS transforms row vectors (p' = p M + T), so M is the transpose of R
                var td = new double[] { R[0], R[3], R[6], R[1], R[4], R[7], R[2], R[5], R[8], M(a[11]), M(a[12]), M(a[13]), 1, 0, 0, 0 };
                comp.Transform2 = (MathTransform)mu.CreateTransform(td);
                if (opened != null) sw.CloseDoc(opened.GetTitle());
                L("addt " + Path.GetFileName(a[1]) + " t " + a[11] + "," + a[12] + "," + a[13]);
                break;
            }
            case "keepbody":   // keepbody: keep only the largest solid body of the current part (Delete/Keep Body feature)
            {
                var bodies = (object[])((PartDoc)model).GetBodies2((int)swBodyType_e.swSolidBody, true);
                Body2 big = null; double bv = -1;
                foreach (Body2 b in bodies)
                {
                    var mp = (double[])b.GetMassProperties(1.0);
                    if (mp[3] > bv) { bv = mp[3]; big = b; }
                }
                model.ClearSelection2(true);
                int ns = 0;
                foreach (Body2 b in bodies) if (b != big) { b.Select2(true, null); ns++; }
                var f = model.FeatureManager.InsertDeleteBody2(false);
                model.ClearSelection2(true);
                L("keepbody: deleted " + ns + " of " + bodies.Length + " bodies, kept volume " + (bv * 1e9).ToString("0") + " mm3, feature " + (f != null));
                if (f == null) throw new Exception("delete body failed");
                break;
            }
            case "movebody":   // movebody <dx dy dz mm>: Move/Copy Body of all solid bodies (the part origin moves onto the part)
            {
                var bodies = (object[])((PartDoc)model).GetBodies2((int)swBodyType_e.swSolidBody, true);
                model.ClearSelection2(true);
                var sd = (SelectData)((SelectionMgr)model.SelectionManager).CreateSelectData();
                sd.Mark = 1;
                foreach (Body2 b in bodies) b.Select2(true, sd);
                var f = model.FeatureManager.InsertMoveCopyBody2(M(a[1]), M(a[2]), M(a[3]), 0, 0, 0, 0, 0, 0, 0, false, 1);
                model.ClearSelection2(true);
                L("movebody " + a[1] + "," + a[2] + "," + a[3] + " bodies " + bodies.Length + " feature " + (f != null));
                if (f == null) throw new Exception("move body failed");
                break;
            }
            case "compboxes":   // compboxes <out.txt>: every leaf component of the current assembly, its file and box in mm
            {
                var sb = new StringBuilder();
                var comps = (object[])((AssemblyDoc)model).GetComponents(false);
                foreach (Component2 c in comps)
                {
                    var ch = (object[])c.GetChildren();
                    if (ch != null && ch.Length > 0) continue;
                    var bx = (double[])c.GetBox(false, false);
                    sb.AppendLine(c.Name2 + "\t" + c.GetPathName() + "\t" + (bx == null ? "" : string.Join(" ", bx.Select(x => (x * 1000).ToString("0.###", System.Globalization.CultureInfo.InvariantCulture)))));
                }
                File.WriteAllText(a[1], sb.ToString(), Encoding.UTF8);
                L("compboxes " + comps.Length);
                break;
            }
            case "verts":   // verts <part path> <out.txt>: every vertex of every solid body, "body x y z" in mm; read-only
            {
                var pre = (ModelDoc2)sw.GetOpenDocumentByName(a[1]);
                var md = pre ?? sw.OpenDoc6(a[1], (int)swDocumentTypes_e.swDocPART,
                    (int)(swOpenDocOptions_e.swOpenDocOptions_Silent | swOpenDocOptions_e.swOpenDocOptions_ReadOnly), "", ref e, ref w);
                if (md == null) throw new Exception("open failed " + a[1] + " err " + e);
                var sb = new StringBuilder();
                var bodies = (object[])((PartDoc)md).GetBodies2((int)swBodyType_e.swSolidBody, false);
                int nb = 0, nv = 0;
                if (bodies != null)
                    foreach (Body2 b in bodies)
                    {
                        var vs = (object[])b.GetVertices();
                        if (vs != null)
                            foreach (Vertex v in vs)
                            {
                                var p = (double[])v.GetPoint();
                                sb.AppendLine(nb + " " + string.Join(" ", p.Select(x => (x * 1000).ToString("R", System.Globalization.CultureInfo.InvariantCulture))));
                                nv++;
                            }
                        nb++;
                    }
                File.WriteAllText(a[2], sb.ToString());
                if (pre == null) sw.CloseDoc(md.GetTitle());
                L("verts " + Path.GetFileName(a[1]) + " bodies " + nb + " vertices " + nv);
                break;
            }
            case "closemodel":
                if (model != null) sw.CloseDoc(model.GetTitle());
                model = null;
                break;
            case "closeall":   // close only the documents this tool opened or created
                CloseMine();
                break;
            case "newdrw":   // newdrw <sheetformat .slddrt> <paper enum name> <scale1> <scale2>
            {
                string tpl = sw.GetUserPreferenceStringValue((int)swUserPreferenceStringValue_e.swDefaultTemplateDrawing);
                var paper = (swDwgPaperSizes_e)Enum.Parse(typeof(swDwgPaperSizes_e), a[2]);
                drwDoc = (ModelDoc2)sw.NewDocument(tpl, (int)paper, 0, 0);
                drw = (DrawingDoc)drwDoc;
                Track(drwDoc);
                views.Clear();
                var sh = (Sheet)drw.GetCurrentSheet();
                bool ok = drw.SetupSheet5(sh.GetName(), (int)paper, (int)swDwgTemplates_e.swDwgTemplateCustom, D(a[3]), D(a[4]), true, a[1], 0, 0, "Default", true);
                if (!noIso) Exec(new[] { "iso" });
                L("newdrw " + Path.GetFileName(a[1]) + " " + a[2] + " setup " + ok);
                break;
            }
            case "sheet":   // add sheet: sheet <name> <sheetformat> <paper> <s1> <s2>
            {
                var paper = (swDwgPaperSizes_e)Enum.Parse(typeof(swDwgPaperSizes_e), a[3]);
                bool ok = drw.NewSheet4(a[1], (int)paper, (int)swDwgTemplates_e.swDwgTemplateCustom, D(a[4]), D(a[5]), true, a[2], 0, 0, "Default", 0, 0, 0, 0, 0, 0);
                L("sheet " + a[1] + " " + ok);
                break;
            }
            case "view":   // view <var> <*Front|*Top|...|*Isometric> <x> <y> [scale1 scale2]
            {
                var v = drw.CreateDrawViewFromModelView3(modelPath, a[2], M(a[3]), M(a[4]), 0);
                if (v == null) throw new Exception("view failed " + a[2]);
                if (a.Length > 6) { v.UseSheetScale = 0; v.ScaleDecimal = D(a[5]) / D(a[6]); }
                if (a.Length > 7 && a[7] == "sheetscale")
                {   // SOLIDWORKS may rescale the sheet to fit the first view: put the planned scale back
                    var sh = (Sheet)drw.GetCurrentSheet();
                    var pr = (double[])sh.GetProperties2();
                    sh.SetScale(D(a[5]), D(a[6]), true, false);
                    v.UseSheetScale = 1;
                    L("sheet scale " + a[5] + ":" + a[6] + " (was " + pr[2] + ":" + pr[3] + ")");
                }
                views[a[1]] = v;
                L("view " + a[1] + " = " + v.GetName2());
                break;
            }
            case "proj":   // proj <var> <parentVar> <x> <y>
            {
                drwDoc.ClearSelection2(true);
                drwDoc.Extension.SelectByID2(views[a[2]].GetName2(), "DRAWINGVIEW", 0, 0, 0, false, 0, null, 0);
                var v = drw.CreateUnfoldedViewAt3(M(a[3]), M(a[4]), 0, false);
                if (v == null) throw new Exception("proj failed");
                views[a[1]] = v;
                L("proj " + a[1] + " = " + v.GetName2());
                break;
            }
            case "display":   // display <var> <hidden|hlv|shaded|shadededges>
            {
                var v = views[a[1]];
                var m = new Dictionary<string, swDisplayMode_e> {
                    {"hidden", swDisplayMode_e.swHIDDEN}, {"hlv", swDisplayMode_e.swHIDDEN_GREYED},
                    {"shaded", swDisplayMode_e.swSHADED}, {"shadededges", swDisplayMode_e.swSHADED_EDGES} };
                v.SetDisplayMode3(false, (int)m[a[2]], false, true);
                break;
            }
            case "tangent":   // tangent <var> <0 visible|1 font|2 removed>
                views[a[1]].SetDisplayTangentEdges2(int.Parse(a[2]));
                break;
            case "section":   // section <var> <parentVar> <x1> <y1> <x2> <y2> <label> <xPlace> <yPlace> [flip]
            {
                drw.ActivateView(views[a[2]].GetName2());
                drwDoc.ClearSelection2(true);
                var seg = drwDoc.SketchManager.CreateLine(M(a[3]), M(a[4]), 0, M(a[5]), M(a[6]), 0);
                if (seg == null) throw new Exception("section line failed");
                drwDoc.ClearSelection2(true);
                seg.Select4(false, null);
                int opt = 0;
                if (a.Length > 10 && a[10] == "flip") opt |= (int)swCreateSectionViewAtOptions_e.swCreateSectionView_ChangeDirection;
                var v = drw.CreateSectionViewAt5(M(a[8]), M(a[9]), 0, a[7], opt, null, 0);
                if (v == null) throw new Exception("section failed " + a[7]);
                views[a[1]] = v;
                L("section " + a[1] + " = " + v.GetName2());
                break;
            }
            case "detail":   // detail <var> <parentVar> <cx> <cy> <r> <label> <x> <y> <scale1> <scale2>
            {
                drw.ActivateView(views[a[2]].GetName2());
                drwDoc.ClearSelection2(true);
                var circ = drwDoc.SketchManager.CreateCircleByRadius(M(a[3]), M(a[4]), 0, M(a[5]));
                circ.Select4(false, null);
                var v = (View)drw.CreateDetailViewAt4(M(a[7]), M(a[8]), 0, (int)swDetViewStyle_e.swDetViewSTANDARD, D(a[9]), D(a[10]), a[6], (int)swDetCircleShowType_e.swDetCircleCIRCLE, true, true, false, 0);
                if (v == null) throw new Exception("detail failed");
                views[a[1]] = v;
                L("detail " + a[1] + " = " + v.GetName2());
                break;
            }
            case "autodim":   // autodim <var>
            {
                drwDoc.ClearSelection2(true);
                drwDoc.Extension.SelectByID2(views[a[1]].GetName2(), "DRAWINGVIEW", 0, 0, 0, false, 0, null, 0);
                int r = drw.AutoDimension((int)swAutodimEntities_e.swAutodimEntitiesAll, (int)swAutodimScheme_e.swAutodimSchemeBaseline,
                    (int)swAutodimHorizontalPlacement_e.swAutodimHorizontalPlacementBelow, (int)swAutodimScheme_e.swAutodimSchemeBaseline,
                    (int)swAutodimVerticalPlacement_e.swAutodimVerticalPlacementLeft);
                L("autodim " + a[1] + " -> " + r);
                break;
            }
            case "modelann":   // import model dimensions into all views
            {
                var r = drw.InsertModelAnnotations3(0, (int)swInsertAnnotation_e.swInsertDimensionsMarkedForDrawing, true, true, false, true);
                L("modelann " + (r == null ? 0 : ((object[])r).Length));
                break;
            }
            case "bom":   // bom <viewVar> <x> <y> <template>
            {
                var bt = views[a[1]].InsertBomTable4(true, M(a[2]), M(a[3]), (int)swBOMConfigurationAnchorType_e.swBOMConfigurationAnchor_BottomRight,
                    (int)swBomType_e.swBomType_TopLevelOnly, "", a[4], false, (int)swNumberingType_e.swNumberingType_Flat, false);
                L("bom " + (bt != null));
                break;
            }
            case "balloons":   // balloons <viewVar>
            {
                drwDoc.ClearSelection2(true);
                drwDoc.Extension.SelectByID2(views[a[1]].GetName2(), "DRAWINGVIEW", 0, 0, 0, false, 0, null, 0);
                var o = drw.CreateAutoBalloonOptions();
                o.Layout = (int)swBalloonLayoutType_e.swDetailingBalloonLayout_Square;
                o.IgnoreMultiple = true;
                o.Style = (int)swBalloonStyle_e.swBS_Circular;
                o.Size = (int)swBalloonFit_e.swBF_2Chars;
                o.UpperTextContent = (int)swBalloonTextContent_e.swBalloonTextItemNumber;
                var r = drw.AutoBalloon5(o);
                L("balloons " + (r == null ? 0 : ((object[])r).Length));
                break;
            }
            case "note":   // note <x> <y> <height mm> <text, \n for new line>
            {
                drwDoc.ClearSelection2(true);
                drw.ActivateSheet(((Sheet)drw.GetCurrentSheet()).GetName());
                var nt = (Note)drwDoc.InsertNote(a[4].Replace("\\n", "\r\n"));
                if (nt == null) throw new Exception("note failed");
                var an = (Annotation)nt.GetAnnotation();
                an.SetPosition2(M(a[1]), M(a[2]), 0);
                var tf = (TextFormat)an.GetTextFormat(0);
                tf.CharHeight = M(a[3]);
                an.SetTextFormat(0, false, tf);
                break;
            }
            case "prop":   // drawing custom property
                drwDoc.Extension.CustomPropertyManager[""].Add3(a[1], (int)swCustomInfoType_e.swCustomInfoText, a[2], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                break;
            case "dumpnotes":
            {
                var sh = (Sheet)drw.GetCurrentSheet();
                var vs = (object[])sh.GetViews();
                var sv = (View)drw.GetFirstView();   // sheet view (format)
                var nt = (Note)sv.GetFirstNote();
                while (nt != null) { L("NOTE [" + nt.PropertyLinkedText + "] = [" + nt.GetText() + "]"); nt = (Note)nt.GetNext(); }
                break;
            }
            case "rebuild":
                drwDoc.ForceRebuild3(false);
                break;
            case "save":   // save <path.slddrw>
            {
                drwDoc.ForceRebuild3(false);
                bool ok = drwDoc.Extension.SaveAs3(a[1], 0, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, null, ref e, ref w);
                L("save " + Path.GetFileName(a[1]) + " " + ok + " err " + e + " warn " + w);
                if (!ok) throw new Exception("save failed");
                break;
            }
            case "pdf":   // pdf <path.pdf> : all sheets
            {
                var ed = (ExportPdfData)sw.GetExportFileData((int)swExportDataFileType_e.swExportPdfData);
                var names = (string[])drw.GetSheetNames();
                ed.SetSheets((int)swExportDataSheetsToExport_e.swExportData_ExportAllSheets, names);
                bool ok = drwDoc.Extension.SaveAs3(a[1], 0, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, ed, null, ref e, ref w);
                L("pdf " + Path.GetFileName(a[1]) + " " + ok + " err " + e);
                break;
            }
            case "closedrw":
                if (drwDoc != null) sw.CloseDoc(drwDoc.GetTitle());
                drw = null; drwDoc = null;
                break;

            case "iso":   // iso <ISO|GOST...> set drafting standard ISO, mm, first angle for the current drawing
            {
                drwDoc.Extension.SetUserPreferenceInteger((int)swUserPreferenceIntegerValue_e.swDetailingDimensionStandard, 0, (int)swDetailingStandard_e.swDetailingStandardISO);
                drwDoc.Extension.SetUserPreferenceInteger((int)swUserPreferenceIntegerValue_e.swUnitSystem, 0, (int)swUnitSystem_e.swUnitSystem_MMGS);
                drwDoc.Extension.SetUserPreferenceToggle((int)swUserPreferenceToggle_e.swDetailingDualDimensions, 0, false);
                drwDoc.Extension.SetUserPreferenceString((int)swUserPreferenceStringValue_e.swDrawingAreaHatchPattern, 0, "ANSI31");
                drwDoc.Extension.SetUserPreferenceInteger((int)swUserPreferenceIntegerValue_e.swDetailingRadialDimLeaderStyle, 0, (int)swDisplayDimensionLeaderText_e.swSolidLeaderHorizontalText);
                foreach (var pre in new[] { "Section", "Detail" })
                {
                    var t = (swUserPreferenceToggle_e)Enum.Parse(typeof(swUserPreferenceToggle_e), "swDetailing" + pre + "ViewLabels_PerStandard");
                    drwDoc.Extension.SetUserPreferenceToggle((int)t, 0, false);
                    var n = (swUserPreferenceIntegerValue_e)Enum.Parse(typeof(swUserPreferenceIntegerValue_e), "swDetailing" + pre + "ViewLabels_Name");
                    drwDoc.Extension.SetUserPreferenceInteger((int)n, 0, (int)swDetailingViewLabelsName_e.swDetailingViewLabelsName_none);
                    var sc = (swUserPreferenceIntegerValue_e)Enum.Parse(typeof(swUserPreferenceIntegerValue_e), "swDetailing" + pre + "ViewLabels_Scale");
                    drwDoc.Extension.SetUserPreferenceInteger((int)sc, 0, (int)swDetailingViewLabelsScale_e.swDetailingViewLabelsScale_none);
                }
                drwDoc.Extension.SetUserPreferenceDouble((int)swUserPreferenceDoubleValue_e.swDrawingAreaHatchScale, 0, 1);
                break;
            }
            case "msection":   // msection <var> <parentVar> <x|y|z> <value mm> <xmin ymin zmin xmax ymax zmax mm> <label> <placeX> <placeY> [flip] [free]
            {
                var v0 = views[a[2]];
                double c = M(a[4]);
                var bb = a[5].Split(' ').Select(M).ToArray();
                double[] lo = { bb[0], bb[1], bb[2] }, hi = { bb[3], bb[4], bb[5] };
                int ax = "xyz".IndexOf(a[3]);
                var pts = new List<double[]>();
                for (int k = 0; k < 3; k++)
                {
                    if (k == ax) continue;
                    var p1 = new double[3]; var p2 = new double[3];
                    for (int j = 0; j < 3; j++) { p1[j] = p2[j] = (lo[j] + hi[j]) / 2; }
                    p1[ax] = p2[ax] = c;
                    p1[k] = lo[k] - 0.004; p2[k] = hi[k] + 0.004;
                    pts.Add(ToSheet(v0, p1)); pts.Add(ToSheet(v0, p2));
                }
                double d0 = Dist(pts[0], pts[1]), d1 = Dist(pts[2], pts[3]);
                var q1 = d0 >= d1 ? pts[0] : pts[2]; var q2 = d0 >= d1 ? pts[1] : pts[3];
                {
                    var ol = (double[])v0.GetOutline();
                    double dx = q2[0] - q1[0], dy = q2[1] - q1[1], len = Math.Sqrt(dx * dx + dy * dy);
                    dx /= len; dy /= len;
                    double ext = 0.006;
                    // push both ends past the outline along the line direction
                    for (int it = 0; it < 400 && q1[0] > ol[0] - ext && q1[0] < ol[2] + ext && q1[1] > ol[1] - ext && q1[1] < ol[3] + ext; it++) { q1[0] -= dx * 0.001; q1[1] -= dy * 0.001; }
                    for (int it = 0; it < 400 && q2[0] > ol[0] - ext && q2[0] < ol[2] + ext && q2[1] > ol[1] - ext && q2[1] < ol[3] + ext; it++) { q2[0] += dx * 0.001; q2[1] += dy * 0.001; }
                }
                L("msection line " + Fmt(q1) + " -> " + Fmt(q2));
                drw.ActivateView(v0.GetName2());
                drwDoc.ClearSelection2(true);
                var sk = (Sketch)v0.GetSketch();
                var tf = sk.ModelToSketchTransform;
                var s1 = SheetToSketch(new[] { q1[0], q1[1], 0.0 }, tf); var s2 = SheetToSketch(new[] { q2[0], q2[1], 0.0 }, tf);
                L("msection sketch " + Fmt(s1) + " -> " + Fmt(s2));
                var seg = drwDoc.SketchManager.CreateLine(s1[0], s1[1], 0, s2[0], s2[1], 0);
                if (seg == null) throw new Exception("section line failed");
                drwDoc.ClearSelection2(true);
                seg.Select4(false, null);
                int opt = 0;
                if (a.Length > 9 && a.Skip(9).Contains("flip")) opt |= (int)swCreateSectionViewAtOptions_e.swCreateSectionView_ChangeDirection;
                var v = drw.CreateSectionViewAt5(M(a[7]), M(a[8]), 0, a[6], opt, null, 0);
                if (v == null) throw new Exception("section failed " + a[6]);
                if (a.Skip(9).Contains("free")) { v.RemoveAlignment(); v.Position = new double[] { M(a[7]), M(a[8]) }; }
                views[a[1]] = v;
                var sl = v0.GetSectionLines() as object[];
                L("section " + a[1] + " = " + v.GetName2() + " at " + Fmt((double[])v.Position) + " parent lines " + (sl == null ? 0 : sl.Length));
                break;
            }
            case "move":   // move <var> <x> <y> [free]
            {
                var v = views[a[1]];
                if (a.Length > 4 && a[4] == "free") v.RemoveAlignment();
                v.Position = new double[] { M(a[2]), M(a[3]) };
                break;
            }
            case "checkview":   // print the view position, outline and where the model box centre lands
            {
                var v = views[a[1]];
                var o = (double[])v.GetOutline();
                L("checkview " + a[1] + " pos " + Fmt((double[])v.Position) + " outline " + Fmt(o) + " scale " + v.ScaleDecimal);
                break;
            }
            case "overall":   // overall <var> <h|v|hv> [paren]
            {
                var v = views[a[1]];
                var ext = Extremes(v);
                if (ext == null) { L("overall " + a[1] + ": no vertices"); break; }
                var o = (double[])v.GetOutline();
                bool paren = a.Length > 3 && a[3] == "paren";
                var made = new List<DisplayDimension>();
                drw.ActivateView(v.GetName2());
                if (a[2].Contains("h"))
                {
                    drwDoc.ClearSelection2(true);
                    v.SelectEntity(ext[0].Item1, false); v.SelectEntity(ext[1].Item1, true);
                    double hx = (ext[0].Item2[0] + ext[1].Item2[0]) / 2, hy = o[3] + 0.007;
                    var dd = (DisplayDimension)drwDoc.AddHorizontalDimension2(hx, hy, 0);
                    if (dd != null) made.Add(dd);
                    if (dd != null && paren) dd.ShowParenthesis = true;
                    L("overall h " + a[1] + " " + (dd != null));
                }
                if (a[2].Contains("v"))
                {
                    drwDoc.ClearSelection2(true);
                    v.SelectEntity(ext[2].Item1, false); v.SelectEntity(ext[3].Item1, true);
                    double vx = o[0] - 0.007, vy = (ext[2].Item2[1] + ext[3].Item2[1]) / 2;
                    var dd = (DisplayDimension)drwDoc.AddVerticalDimension2(vx, vy, 0);
                    if (dd != null) made.Add(dd);
                    if (dd != null && paren) dd.ShowParenthesis = true;
                    L("overall v " + a[1] + " " + (dd != null));
                }
                drwDoc.ClearSelection2(true);
                foreach (var dd in made) ((Annotation)dd.GetAnnotation()).Select3(true, null);
                bool arr = drwDoc.Extension.AlignDimensions((int)swAlignDimensionType_e.swAlignDimensionType_AutoArrange, 0.006);
                drwDoc.ClearSelection2(true);
                foreach (var dd in made) L("  dimtext " + Fmt((double[])((Annotation)dd.GetAnnotation()).GetPosition()) + " arranged " + arr);
                break;
            }
            case "pn":   // pn <part/assembly path> <part number> <description> <material> <weight>  (opens, writes, saves, closes)
            {
                int type = a[1].ToLower().EndsWith(".sldasm") ? (int)swDocumentTypes_e.swDocASSEMBLY : (int)swDocumentTypes_e.swDocPART;
                var m = sw.OpenDoc6(a[1], type, (int)swOpenDocOptions_e.swOpenDocOptions_Silent, "", ref e, ref w);
                if (m == null) throw new Exception("open failed " + a[1]);
                var cfg = (Configuration)m.GetActiveConfiguration();
                cfg.UseAlternateNameInBOM = true;
                cfg.AlternateName = a[2];
                var cpm = m.Extension.CustomPropertyManager[""];
                cpm.Add3("Description", (int)swCustomInfoType_e.swCustomInfoText, a[3], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                cpm.Add3("PartNo", (int)swCustomInfoType_e.swCustomInfoText, a[2], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                if (a.Length > 4 && a[4] != "") cpm.Add3("Material", (int)swCustomInfoType_e.swCustomInfoText, a[4], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                if (a.Length > 5 && a[5] != "") cpm.Add3("Weight", (int)swCustomInfoType_e.swCustomInfoText, a[5], (int)swCustomPropertyAddOption_e.swCustomPropertyReplaceValue);
                bool ok = m.Save3((int)swSaveAsOptions_e.swSaveAsOptions_Silent, ref e, ref w);
                L("pn " + Path.GetFileName(a[1]) + " " + a[2] + " saved " + ok + " err " + e);
                sw.CloseDoc(m.GetTitle());
                break;
            }
            case "bomt":   // bomt <viewVar> <x right> <y bottom> <template> <titles separated by |>
            {
                var vm = (ModelDoc2)views[a[1]].ReferencedDocument;
                string cfgName = views[a[1]].ReferencedConfiguration;
                var bt = views[a[1]].InsertBomTable4(false, M(a[2]), M(a[3]), (int)swBOMConfigurationAnchorType_e.swBOMConfigurationAnchor_BottomRight,
                    (int)swBomType_e.swBomType_TopLevelOnly, cfgName, a[4], false, (int)swNumberingType_e.swNumberingType_Flat, false);
                if (bt == null) throw new Exception("bom failed");
                var ta = (TableAnnotation)bt;
                var t = a[5].Split('|');
                for (int i = 0; i < t.Length && i < ta.ColumnCount; i++) ta.SetColumnTitle(i, t[i]);
                L("bom rows " + ta.RowCount + " cols " + ta.ColumnCount);
                break;
            }
            case "mem":
            {
                var pr = System.Diagnostics.Process.GetProcessesByName("SLDWORKS");
                foreach (var x in pr) { x.Refresh(); L("mem SLDWORKS private MB " + (x.PrivateMemorySize64 >> 20) + " | commit available MB " + CommitAvailMb()); }
                break;
            }

            case "zview":   // zview <name> <turn about Z deg> <tilt deg>: a named 3D view with Z up, stored in the current model
            {
                model.ShowNamedView2("", (int)swStandardViews_e.swBottomView);
                var mv = (ModelView)model.ActiveView;
                mv.RotateAboutCenter(0, D(a[2]) * Math.PI / 180);
                mv.RotateAboutCenter(D(a[3]) * Math.PI / 180, 0);
                model.DeleteNamedView(a[1]);
                model.NameView(a[1]);
                L("zview " + a[1]);
                break;
            }
            case "savemodelinplace":
            {
                bool ok = model.Save3((int)swSaveAsOptions_e.swSaveAsOptions_Silent, ref e, ref w);
                L("savemodelinplace " + ok + " err " + e + " warn " + w);
                break;
            }
            case "importstep":   // importstep <step> <out.sldprt>
            {
                var imp = (ImportStepData)sw.GetImportFileData(a[1]);
                var m = (ModelDoc2)sw.LoadFile4(a[1], "r", imp, ref e);
                if (m == null) throw new Exception("import failed err " + e);
                Track(m);
                bool ok = m.Extension.SaveAs3(a[2], 0, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, null, ref e, ref w);
                L("importstep " + Path.GetFileName(a[2]) + " " + ok + " type " + m.GetType());
                sw.CloseDoc(m.GetTitle());
                break;
            }

            case "diag":   // diag <var>
            {
                var v = views[a[1]];
                int sz; int nsl = v.GetSectionLineCount2(out sz);
                L("diag " + a[1] + " type " + v.Type + " faceHatches " + v.GetFaceHatchCount() + " sectionLines " + nsl + " display " + v.GetDisplayMode2());
                break;
            }
            case "noiso":
                noIso = true;
                break;

            case "opendrw":   // opendrw <path.slddrw>: open, activate, zoom to fit (left open for a screenshot)
            {
                var d = sw.OpenDoc6(a[1], (int)swDocumentTypes_e.swDocDRAWING, (int)swOpenDocOptions_e.swOpenDocOptions_Silent, "", ref e, ref w);
                Track(d);
                sw.ActivateDoc3(d.GetTitle(), false, 0, ref e);
                d.ViewZoomtofit2();
                drwDoc = d; drw = (DrawingDoc)d;
                L("opendrw " + (d != null) + " err " + e);
                break;
            }
            case "zoomsheet":   // zoomsheet <x1> <y1> <x2> <y2> mm
                drwDoc.ViewZoomTo2(M(a[1]), M(a[2]), 0, M(a[3]), M(a[4]), 0);
                break;

            case "prefs":   // prefs <regex>: print document preferences of the current drawing whose enum name matches
            {
                var rx = new System.Text.RegularExpressions.Regex(a[1], System.Text.RegularExpressions.RegexOptions.IgnoreCase);
                var ex = drwDoc.Extension;
                foreach (swUserPreferenceToggle_e t in Enum.GetValues(typeof(swUserPreferenceToggle_e))) if (rx.IsMatch(t.ToString())) L("T " + t + " = " + ex.GetUserPreferenceToggle((int)t, 0));
                foreach (swUserPreferenceIntegerValue_e t in Enum.GetValues(typeof(swUserPreferenceIntegerValue_e))) if (rx.IsMatch(t.ToString())) L("I " + t + " = " + ex.GetUserPreferenceInteger((int)t, 0));
                foreach (swUserPreferenceStringValue_e t in Enum.GetValues(typeof(swUserPreferenceStringValue_e))) if (rx.IsMatch(t.ToString())) L("S " + t + " = " + ex.GetUserPreferenceString((int)t, 0));
                foreach (swUserPreferenceDoubleValue_e t in Enum.GetValues(typeof(swUserPreferenceDoubleValue_e))) if (rx.IsMatch(t.ToString())) L("D " + t + " = " + ex.GetUserPreferenceDouble((int)t, 0));
                break;
            }
            case "hidden":   // list hidden types for display
            {
                foreach (swUserPreferenceToggle_e t in Enum.GetValues(typeof(swUserPreferenceToggle_e))) if (t.ToString().StartsWith("swDisplay")) L("T " + t + " = " + drwDoc.Extension.GetUserPreferenceToggle((int)t, 0));
                break;
            }

            case "hatch":   // hatch <pattern> <scale>: crosshatch of the current model (part) used by section views
            {
                var ex = model.Extension;
                bool ok = ex.SetUserPreferenceString((int)swUserPreferenceStringValue_e.swMaterialPropertyCrosshatchPattern, 0, a[1]);
                ex.SetUserPreferenceDouble((int)swUserPreferenceDoubleValue_e.swMaterialPropertyCrosshatchScale, 0, D(a[2]));
                ex.SetUserPreferenceDouble((int)swUserPreferenceDoubleValue_e.swMaterialPropertyCrosshatchAngle, 0, 0);
                L("hatch " + ok + " -> " + ex.GetUserPreferenceString((int)swUserPreferenceStringValue_e.swMaterialPropertyCrosshatchPattern, 0));
                break;
            }

            case "seclines":   // seclines <var>: section line info of a parent view
            {
                var v = views[a[1]];
                var info = v.GetSectionLineInfo2() as double[];
                L("seclines " + a[1] + " " + (info == null ? "null" : string.Join(",", info.Select(x => x.ToString("0.####", System.Globalization.CultureInfo.InvariantCulture)))));
                break;
            }

            case "tbfont":   // tbfont <text in linked property> <char height mm>: shrink a title block field
            {
                var sv = (View)drw.GetFirstView();
                var nt = (Note)sv.GetFirstNote();
                int k = 0;
                while (nt != null)
                {
                    if (nt.PropertyLinkedText.Contains(a[1]))
                    {
                        var an = (Annotation)nt.GetAnnotation();
                        var tf = (TextFormat)an.GetTextFormat(0);
                        tf.CharHeight = M(a[2]);
                        if (a.Length > 3) tf.WidthFactor = D(a[3]);
                        an.SetTextFormat(0, false, tf);
                        if (a.Length > 5)
                        {
                            nt.SetTextJustification((int)swTextJustification_e.swTextJustificationCenter);
                            an.SetPosition2(M(a[4]), M(a[5]), 0);
                        }
                        var pos = (double[])an.GetPosition();
                        L("  tb note at " + Fmt(pos) + " size " + nt.GetExtent() );
                        k++;
                    }
                    nt = (Note)nt.GetNext();
                }
                L("tbfont " + a[1] + " " + k);
                break;
            }

            case "altname":   // altname <part number shown in parent BOMs> for the current model
            {
                var cfg = (Configuration)model.GetActiveConfiguration();
                cfg.UseAlternateNameInBOM = true;
                cfg.AlternateName = a[1];
                break;
            }

            case "exitapp":   // graceful quit, only when SOLIDWORKS has no documents open (user-approved recycle)
            {
                int n = sw.GetDocumentCount();
                L("exitapp: open documents " + n);
                if (n != 0) throw new Exception("documents are open; not quitting");
                sw.ExitApp();
                L("exitapp sent");
                break;
            }

            case "keepin":   // keepin <var> <xmin> <ymin> <xmax> <ymax>: shift a view so its outline lies inside the box (mm)
            {
                var v = views[a[1]];
                var o = (double[])v.GetOutline();
                double dx = 0, dy = 0;
                if (o[0] < M(a[2])) dx = M(a[2]) - o[0]; else if (o[2] > M(a[4])) dx = M(a[4]) - o[2];
                if (o[1] < M(a[3])) dy = M(a[3]) - o[1]; else if (o[3] > M(a[5])) dy = M(a[5]) - o[3];
                if (dx != 0 || dy != 0)
                {
                    v.RemoveAlignment();
                    var pos = (double[])v.Position;
                    v.Position = new double[] { pos[0] + dx, pos[1] + dy };
                }
                L("keepin " + a[1] + " outline " + Fmt(o) + " shift " + (dx * 1000).ToString("0.0") + "," + (dy * 1000).ToString("0.0"));
                break;
            }

            case "featdims":   // featdims <var> <h|v|hv> <side: below|above|left|right> [maxCount] [dia]
            {
                var v = views[a[1]];
                int maxN = a.Length > 4 ? int.Parse(a[4]) : 30;
                bool dia = a.Length > 5 && a[5] == "dia";
                var o = (double[])v.GetOutline();
                drw.ActivateView(v.GetName2());
                // collect edges with sheet-space geometry
                var lines = new List<Tuple<Entity, double[], double[]>>();   // entity, p1, p2
                var circles = new List<Tuple<Entity, double[], double>>();   // entity, centre, radius (sheet)
                var comps = v.GetVisibleComponents() as object[];
                if (comps == null || comps.Length == 0) comps = new object[] { null };
                foreach (var co in comps)
                {
                    var comp = co as Component2;
                    var ents = v.GetVisibleEntities2(comp, (int)swViewEntityType_e.swViewEntityType_Edge) as object[];
                    if (ents == null) continue;
                    MathTransform ct = comp != null ? comp.Transform2 : null;
                    foreach (var en in ents)
                    {
                        var ed = en as Edge; if (ed == null) continue;
                        var cv = (Curve)ed.GetCurve();
                        var cp = ed.GetCurveParams3() as CurveParamData;
                        if (cp == null) continue;
                        var sp = Xf((double[])cp.StartPoint, ct, v); var ep = Xf((double[])cp.EndPoint, ct, v);
                        if (cv.IsCircle())
                        {
                            var cc = (double[])cv.CircleParams;   // centre xyz, axis xyz, radius
                            var c = Xf(new[] { cc[0], cc[1], cc[2] }, ct, v);
                            // only circles seen face-on: start and end at the same distance from the centre in the sheet
                            double r1 = Dist(sp, c);
                            if (Math.Abs(r1 - cc[6] * v.ScaleDecimal) < 1e-5 && Dist(sp, ep) < 1e-6) circles.Add(Tuple.Create((Entity)en, c, cc[6]));
                        }
                        else if (cv.IsLine() && Dist(sp, ep) > 0.0015) lines.Add(Tuple.Create((Entity)en, sp, ep));
                    }
                }
                var ext = Extremes(v);
                double sc = v.ScaleDecimal;
                foreach (var axis in a[2])
                {
                    if (axis != 'h' && axis != 'v') continue;
                    bool h = axis == 'h';   // horizontal ordinates measure x
                    int k = h ? 0 : 1;
                    // candidate targets: circle centres and axis-perpendicular lines
                    var targ = new List<Tuple<Entity, double>>();
                    foreach (var c in circles) targ.Add(Tuple.Create(c.Item1, c.Item2[k]));
                    foreach (var l in lines)
                    {
                        double d0 = Math.Abs(l.Item2[k] - l.Item3[k]), d1 = Math.Abs(l.Item2[1 - k] - l.Item3[1 - k]);
                        if (d0 < 2e-5 && d1 > 0.002) targ.Add(Tuple.Create(l.Item1, l.Item2[k]));
                    }
                    var baseV = h ? ext[0] : ext[2];
                    double b0 = baseV.Item2[k];
                    var pick = new List<Tuple<Entity, double>>();
                    foreach (var t in targ.OrderBy(t => t.Item2))
                    {
                        if (Math.Abs(t.Item2 - b0) / sc * 1000 < 0.3) continue;
                        if (pick.Any(p => Math.Abs(p.Item2 - t.Item2) / sc * 1000 < 0.4)) continue;
                        pick.Add(t);
                    }
                    if (pick.Count > maxN) { L("featdims " + a[1] + " " + axis + ": " + pick.Count + " positions, keeping " + maxN); pick = pick.Where((t, i) => i % (int)Math.Ceiling(pick.Count / (double)maxN) == 0).ToList(); }
                    if (pick.Count == 0) continue;
                    drwDoc.ClearSelection2(true);
                    v.SelectEntity(baseV.Item1, false);
                    foreach (var t in pick) v.SelectEntity(t.Item1, true);
                    string side = a[3];
                    double px = h ? (o[0] + o[2]) / 2 : (side == "left" ? o[0] - 0.012 : o[2] + 0.012);
                    double py = h ? (side == "above" ? o[3] + 0.012 : o[1] - 0.012) : (o[1] + o[3]) / 2;
                    int ok = drw.AddOrdinateDimension2(h ? (int)swAddOrdinateDims_e.swHorizontalOrdinate : (int)swAddOrdinateDims_e.swVerticalOrdinate, px, py, 0);
                    L("featdims " + a[1] + " " + axis + " " + pick.Count + " ordinates -> " + ok);
                    drwDoc.ClearSelection2(true);
                }
                if (dia)
                {
                    var groups = circles.GroupBy(c => Math.Round(c.Item3 * 2000, 1)).OrderBy(g => g.Min(c => c.Item2[0])).ToList();
                    double span = (o[2] - o[0]) / Math.Max(1, groups.Count);
                    int gi = 0;
                    foreach (var g in groups)
                    {
                        var c = g.OrderBy(x => x.Item2[0]).First();
                        int n = g.Select(x => Math.Round(x.Item2[0] * 1e4) + "," + Math.Round(x.Item2[1] * 1e4)).Distinct().Count();
                        drwDoc.ClearSelection2(true);
                        v.SelectEntity(c.Item1, false);
                        double rr = c.Item3 * sc;
                        var dd = (DisplayDimension)drwDoc.AddDiameterDimension2(o[0] + (gi + 0.3) * span, o[3] + 0.006 + (gi % 2) * 0.006, 0);
                        if (dd != null && n > 1) dd.SetText((int)swDimensionTextParts_e.swDimensionTextPrefix, n + "× ");
                        L("  dia " + g.Key + " mm x" + n + " -> " + (dd != null));
                        gi++;
                    }
                }
                drwDoc.ClearSelection2(true);
                break;
            }

            case "autoord":   // autoord <var>: SOLIDWORKS auto-dimension of a view, ordinate scheme, below and right
            {
                var v = views[a[1]];
                drwDoc.ClearSelection2(true);
                drwDoc.Extension.SelectByID2(v.GetName2(), "DRAWINGVIEW", 0, 0, 0, false, 0, null, 0);
                int r = drw.AutoDimension((int)swAutodimEntities_e.swAutodimEntitiesAll, (int)swAutodimScheme_e.swAutodimSchemeOrdinate,
                    (int)swAutodimHorizontalPlacement_e.swAutodimHorizontalPlacementBelow, (int)swAutodimScheme_e.swAutodimSchemeOrdinate,
                    (int)swAutodimVerticalPlacement_e.swAutodimVerticalPlacementRight);
                L("autoord " + a[1] + " -> " + r);
                drwDoc.ClearSelection2(true);
                break;
            }

            case "autoordsel":   // autoordsel <var> <circles|all>: ordinate auto-dimension of preselected edges only (closed circles; plus axis lines with "all")
            {
                var v = views[a[1]];
                bool withLines = a[2] == "all";
                drwDoc.ClearSelection2(true);
                drw.ActivateView(v.GetName2());
                var comps = v.GetVisibleComponents() as object[];
                if (comps == null || comps.Length == 0) comps = new object[] { null };
                var seen = new HashSet<string>();
                int n = 0;
                foreach (var co in comps)
                {
                    var comp = co as Component2;
                    var ents = v.GetVisibleEntities2(comp, (int)swViewEntityType_e.swViewEntityType_Edge) as object[];
                    if (ents == null) continue;
                    MathTransform ct = comp != null ? comp.Transform2 : null;
                    foreach (var en in ents)
                    {
                        var ed = en as Edge; if (ed == null) continue;
                        var cv = (Curve)ed.GetCurve();
                        var cp = ed.GetCurveParams3() as CurveParamData;
                        if (cp == null) continue;
                        var sp = Xf((double[])cp.StartPoint, ct, v); var ep = Xf((double[])cp.EndPoint, ct, v);
                        string key = null;
                        if (cv.IsCircle())
                        {
                            var cc = (double[])cv.CircleParams;
                            var c = Xf(new[] { cc[0], cc[1], cc[2] }, ct, v);
                            if (Dist(sp, ep) > 1e-6 || Math.Abs(Dist(sp, c) - cc[6] * v.ScaleDecimal) > 1e-5) continue;   // full circles seen face-on only
                            key = "c" + Math.Round(c[0] * 2e4) + "," + Math.Round(c[1] * 2e4) + "," + Math.Round(cc[6] * 2e4);
                        }
                        else if (withLines && cv.IsLine() && Dist(sp, ep) > 0.003 && (Math.Abs(sp[0] - ep[0]) < 2e-5 || Math.Abs(sp[1] - ep[1]) < 2e-5))
                            key = "l" + Math.Round(sp[0] * 2e3) + "," + Math.Round(sp[1] * 2e3) + "," + Math.Round(ep[0] * 2e3) + "," + Math.Round(ep[1] * 2e3);
                        if (key == null || !seen.Add(key)) continue;
                        v.SelectEntity((Entity)en, true);
                        n++;
                    }
                }
                int r = drw.AutoDimension((int)swAutodimEntities_e.swAutodimEntitiesBasedOnPreselect, (int)swAutodimScheme_e.swAutodimSchemeOrdinate,
                    (int)swAutodimHorizontalPlacement_e.swAutodimHorizontalPlacementBelow, (int)swAutodimScheme_e.swAutodimSchemeOrdinate,
                    (int)swAutodimVerticalPlacement_e.swAutodimVerticalPlacementRight);
                L("autoordsel " + a[1] + " " + a[2] + ": " + n + " edges -> " + r);
                drwDoc.ClearSelection2(true);
                break;
            }

            case "deldia":   // deldia <var>: delete the diameter and radius dimensions of a view
            {
                var v = views[a[1]];
                drwDoc.ClearSelection2(true);
                int n = 0;
                var dd = (DisplayDimension)v.GetFirstDisplayDimension5();
                while (dd != null)
                {
                    var t = dd.Type2;
                    if (t == (int)swDimensionType_e.swDiameterDimension || t == (int)swDimensionType_e.swRadialDimension)
                    { ((Annotation)dd.GetAnnotation()).Select3(true, null); n++; }
                    dd = (DisplayDimension)dd.GetNext5();
                }
                if (n > 0) drwDoc.Extension.DeleteSelection2((int)swDeleteSelectionOptions_e.swDelete_Absorbed);
                drwDoc.ClearSelection2(true);
                L("deldia " + a[1] + " " + n);
                break;
            }
            case "try":   // try <command...> : same command, error logged but not fatal
                Exec(a.Skip(1).ToArray());
                break;
            default:
                throw new Exception("unknown command " + a[0]);
        }
    }
}

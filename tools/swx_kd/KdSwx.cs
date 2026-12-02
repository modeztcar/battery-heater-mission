// KdSwx: builds editable SOLIDWORKS drawings (SLDDRW) for the RevO design package.
// Drives an already running SOLIDWORKS 2022 over COM. Writes only into the folders given on the command line.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

public static class KdSwx
{
    static SldWorks sw;
    static StreamWriter log;

    static void L(string s) { Console.WriteLine(s); if (log != null) { log.WriteLine(s); log.Flush(); } }

    public static int Main(string[] args)
    {
        Console.OutputEncoding = Encoding.UTF8;
        var jobPath = args[0];
        log = new StreamWriter(Path.ChangeExtension(jobPath, ".log"), false, Encoding.UTF8);
        try
        {
            foreach (var pid in new[] { "SldWorks.Application", "SldWorks.Application.30" })
            {
                try { sw = (SldWorks)Marshal.GetActiveObject(pid); L("attached via " + pid); break; }
                catch (Exception e) { L("no " + pid + ": " + e.Message); }
            }
            if (sw == null)
            {
                // A SOLIDWORKS started as a COM server is not in the ROT; its class factory hands out the running instance.
                var before = System.Diagnostics.Process.GetProcessesByName("SLDWORKS");
                if (before.Length != 1) { L("expected exactly one running SLDWORKS, found " + before.Length + "; not attaching."); return 2; }
                sw = (SldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application"));
                var after = System.Diagnostics.Process.GetProcessesByName("SLDWORKS");
                L("attached via class factory; SLDWORKS processes before " + before.Length + " after " + after.Length + " pid " + before[0].Id);
                if (after.Length != 1) { L("a second SOLIDWORKS appeared; stopping."); return 3; }
            }
            L("SW " + sw.RevisionNumber());
            int failed = 0;
            foreach (var jp in args)
            {
                long c = Job.CommitAvailMb();
                if (c < 1800) { L("=== NEED RECYCLE before " + Path.GetFileName(jp) + ": commit available " + c + " MB"); return 10; }
                L("=== job " + Path.GetFileName(jp));
                try { Job.Run(sw, File.ReadAllLines(jp, Encoding.UTF8), L); L("=== ok " + Path.GetFileName(jp)); }
                catch (Exception e) { failed++; L("=== FAILED " + Path.GetFileName(jp) + ": " + e.Message); Job.CloseMine(); }
            }
            return failed;
        }
        catch (Exception e) { L("FATAL " + e); return 1; }
        finally { log.Close(); }
    }
}

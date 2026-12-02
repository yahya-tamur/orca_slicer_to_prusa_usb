// "Open with" launcher for .bgcode files: runs the USB print helper (usb_print_host.py) on the files.
//
// Windows' "Select an app" dialog lists apps by their executable, so an entry that runs pythonw.exe
// directly can be merged with Python or left out. This small program gives the entry its own
// executable and name. usb_print_host.py compiles it with the C# compiler that comes with Windows
// (into %LOCALAPPDATA%\OrcaUsbBgcode) and writes launcher.txt next to it:
//     line 1: pythonw.exe
//     line 2: usb_print_host.py
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("USB / PrusaLink export")]
[assembly: AssemblyProduct("USB / PrusaLink export")]

static class Launcher
{
    static string Quote(string s) { return "\"" + s.Replace("\"", "\\\"") + "\""; }

    static int Main(string[] args)
    {
        string dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        try
        {
            string[] lines = File.ReadAllLines(Path.Combine(dir, "launcher.txt"));
            var cmd = new StringBuilder(Quote(lines[1].Trim()));
            foreach (string a in args) cmd.Append(' ').Append(Quote(a));
            var info = new ProcessStartInfo(lines[0].Trim(), cmd.ToString());
            info.UseShellExecute = false;
            Process.Start(info);
            return 0;
        }
        catch (Exception e)
        {
            MessageBox.Show("Couldn't start the USB export helper:\n" + e.Message, "USB export",
                            MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}

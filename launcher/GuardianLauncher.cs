using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class GuardianLauncher
{
    [STAThread]
    private static void Main()
    {
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(folder, @".venv\Scripts\pythonw.exe");
        if (!File.Exists(python))
        {
            MessageBox.Show("Guardian's Python environment was not found. See README.md for setup.",
                "Guardian", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        try
        {
            var start = new ProcessStartInfo(python, "-m guardian");
            start.WorkingDirectory = folder;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            string previous = start.EnvironmentVariables["PYTHONPATH"];
            start.EnvironmentVariables["PYTHONPATH"] = Path.Combine(folder, "src") +
                (String.IsNullOrEmpty(previous) ? "" : ";" + previous);
            Process.Start(start);
        }
        catch (Exception error)
        {
            MessageBox.Show("Guardian could not start. " + error.Message,
                "Guardian", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}

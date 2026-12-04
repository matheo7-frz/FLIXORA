// FLIXORA pour PC : se connecte au serveur FLIXORA avec un code d'invitation,
// puis ouvre l'interface (façon Netflix) dans sa propre fenêtre.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("FLIXORA")]
[assembly: System.Reflection.AssemblyProduct("FLIXORA")]
[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]

namespace Flixora
{
    static class Program
    {
        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
        }
    }

    class Config
    {
        public string Key = "", Name = "", Who = "";
        public List<string> Hosts = new List<string>();

        static string Dir { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "FLIXORA"); } }
        static string FilePath { get { return Path.Combine(Dir, "pc-client.txt"); } }

        public static Config Load()
        {
            try
            {
                if (!File.Exists(FilePath)) return null;
                string[] l = File.ReadAllLines(FilePath, Encoding.UTF8);
                if (l.Length < 3 || l[0].Trim() == "") return null;
                Config c = new Config();
                c.Key = l[0].Trim(); c.Name = l[1].Trim();
                foreach (string h in l[2].Split(',')) if (h.Trim() != "") c.Hosts.Add(h.Trim());
                if (l.Length > 3) c.Who = l[3].Trim();
                return c;
            }
            catch { return null; }
        }

        public void Save()
        {
            Directory.CreateDirectory(Dir);
            File.WriteAllLines(FilePath, new string[] { Key, Name, string.Join(",", Hosts.ToArray()), Who }, Encoding.UTF8);
        }

        public static void Forget() { try { File.Delete(FilePath); } catch { } }

        /// code d'invitation « FLIXORA-… » créé dans FLIXORA Server
        public static Config FromInvite(string code)
        {
            code = (code ?? "").Trim();
            int i = code.IndexOf("FLIXORA-");
            if (i < 0) return null;
            string b = code.Substring(i + 8).Trim();
            int sp = b.IndexOfAny(new char[] { ' ', '\r', '\n', '\t' });
            if (sp > 0) b = b.Substring(0, sp);
            b = b.Replace('-', '+').Replace('_', '/');
            while (b.Length % 4 != 0) b += "=";
            try
            {
                string json = Encoding.UTF8.GetString(Convert.FromBase64String(b));
                var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json);
                Config c = new Config();
                c.Key = d.ContainsKey("c") ? Convert.ToString(d["c"]) : "";
                c.Name = d.ContainsKey("n") ? Convert.ToString(d["n"]) : "PC";
                if (d.ContainsKey("h") && d["h"] is IEnumerable)
                    foreach (object h in (IEnumerable)d["h"]) c.Hosts.Add(Convert.ToString(h));
                if (c.Key == "" || c.Hosts.Count == 0) return null;
                return c;
            }
            catch { return null; }
        }
    }

    class MainForm : Form
    {
        static readonly Color BG = Color.FromArgb(14, 14, 16), PANEL = Color.FromArgb(28, 28, 32),
            RED = Color.FromArgb(229, 9, 20), TXT = Color.FromArgb(242, 242, 243), DIM = Color.FromArgb(161, 161, 170);

        Label status, title;
        TextBox codeBox;
        Button mainBtn, otherBtn;
        Config cfg;
        volatile bool busy;

        public MainForm()
        {
            Text = "FLIXORA";
            BackColor = BG;
            ForeColor = TXT;
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(520, 400);
            Font = new Font("Segoe UI", 10f);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            PictureBox logo = new PictureBox();
            logo.Size = new Size(64, 64);
            logo.Location = new Point((520 - 64) / 2, 34);
            logo.SizeMode = PictureBoxSizeMode.Zoom;
            try { logo.Image = new Icon(Icon, 256, 256).ToBitmap(); } catch { }
            Controls.Add(logo);

            Label brand = new Label();
            brand.Text = "FLIXORA";
            brand.ForeColor = RED;
            brand.Font = new Font("Segoe UI Black", 24f, FontStyle.Bold);
            brand.TextAlign = ContentAlignment.MiddleCenter;
            brand.SetBounds(0, 104, 520, 46);
            Controls.Add(brand);

            title = new Label();
            title.ForeColor = DIM;
            title.TextAlign = ContentAlignment.MiddleCenter;
            title.SetBounds(30, 152, 460, 44);
            Controls.Add(title);

            codeBox = new TextBox();
            codeBox.BackColor = PANEL;
            codeBox.ForeColor = TXT;
            codeBox.BorderStyle = BorderStyle.FixedSingle;
            codeBox.Font = new Font("Consolas", 10f);
            codeBox.SetBounds(60, 206, 400, 28);
            codeBox.KeyDown += delegate (object s, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; OnMain(); } };
            Controls.Add(codeBox);

            status = new Label();
            status.ForeColor = DIM;
            status.TextAlign = ContentAlignment.MiddleCenter;
            status.SetBounds(30, 244, 460, 48);
            Controls.Add(status);

            mainBtn = MakeButton("Se connecter", true);
            mainBtn.SetBounds(60, 300, 400, 42);
            mainBtn.Click += delegate { OnMain(); };
            Controls.Add(mainBtn);

            otherBtn = MakeButton("Changer de code d'invitation", false);
            otherBtn.SetBounds(60, 350, 400, 32);
            otherBtn.Click += delegate { Config.Forget(); cfg = null; ShowCodeScreen(""); };
            Controls.Add(otherBtn);

            cfg = Config.Load();
            if (cfg == null) ShowCodeScreen("");
            else Shown += delegate { Connect(); };
        }

        Button MakeButton(string text, bool primary)
        {
            Button b = new Button();
            b.Text = text;
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderSize = 0;
            b.BackColor = primary ? RED : BG;
            b.ForeColor = primary ? Color.White : DIM;
            b.Font = new Font("Segoe UI Semibold", primary ? 11f : 9f);
            b.Cursor = Cursors.Hand;
            return b;
        }

        void ShowCodeScreen(string msg)
        {
            title.Text = "Colle le code d'invitation que tu as reçu\n(il commence par FLIXORA-)";
            codeBox.Visible = true;
            codeBox.Text = "";
            otherBtn.Visible = false;
            mainBtn.Text = "Se connecter";
            mainBtn.Enabled = true;
            SetStatus(msg, msg != "");
            try { if (Clipboard.ContainsText() && Clipboard.GetText().Contains("FLIXORA-")) codeBox.Text = Clipboard.GetText().Trim(); } catch { }
            codeBox.Focus();
        }

        void SetStatus(string t, bool error)
        {
            status.Text = t;
            status.ForeColor = error ? Color.FromArgb(255, 93, 93) : DIM;
        }

        void OnMain()
        {
            if (busy) return;
            if (codeBox.Visible)
            {
                Config c = Config.FromInvite(codeBox.Text);
                if (c == null) { SetStatus("Ce n'est pas un code d'invitation FLIXORA valide.\nCopie tout le code, il commence par FLIXORA-.", true); return; }
                cfg = c;
            }
            Connect();
        }

        void Connect()
        {
            if (cfg == null) { ShowCodeScreen(""); return; }
            busy = true;
            codeBox.Visible = false;
            otherBtn.Visible = false;
            mainBtn.Enabled = false;
            mainBtn.Text = "Connexion…";
            title.Text = "Bibliothèque de " + cfg.Name;
            SetStatus("Recherche du serveur…", false);
            Config c = cfg;
            Thread t = new Thread(delegate ()
            {
                string found = FindHost(c);
                BeginInvoke((MethodInvoker)delegate { Connected(c, found); });
            });
            t.IsBackground = true;
            t.Start();
        }

        void Connected(Config c, string host)
        {
            busy = false;
            if (host == null)
            {
                title.Text = "Bibliothèque de " + c.Name;
                SetStatus("Serveur introuvable. Le PC de " + c.Name + " doit être allumé avec FLIXORA Server ouvert.\nHors de la maison : Tailscale doit être connecté sur ce PC.", true);
                mainBtn.Text = "Réessayer";
                mainBtn.Enabled = true;
                otherBtn.Visible = true;
                return;
            }
            if (host == "CODE")
            {
                Config.Forget();
                cfg = null;
                ShowCodeScreen("Ton accès a été retiré ou le code n'est plus valable.\nDemande une nouvelle invitation.");
                return;
            }
            // le serveur peut annoncer de nouvelles adresses : on garde la bonne en premier
            c.Hosts.Remove(host);
            c.Hosts.Insert(0, host);
            c.Save();
            SetStatus("Ouverture de FLIXORA…", false);
            string url = "http://" + host + "/app?k=" + Uri.EscapeDataString(c.Key);
            if (OpenWindow(url)) { Close(); return; }
            mainBtn.Text = "Réessayer";
            mainBtn.Enabled = true;
            SetStatus("Impossible d'ouvrir la fenêtre FLIXORA (Microsoft Edge est introuvable).", true);
        }

        /// essaie toutes les adresses du serveur en même temps ; renvoie la première qui répond
        static string FindHost(Config c)
        {
            string result = null;
            bool wrongCode = false;
            object lk = new object();
            List<Thread> threads = new List<Thread>();
            foreach (string h0 in c.Hosts)
            {
                string h = h0;
                Thread t = new Thread(delegate ()
                {
                    int r = Ping(h, c.Key);
                    lock (lk)
                    {
                        if (r == 1 && result == null) result = h;
                        if (r == 2) wrongCode = true;
                    }
                });
                t.IsBackground = true;
                t.Start();
                threads.Add(t);
            }
            DateTime end = DateTime.Now.AddSeconds(9);
            while (DateTime.Now < end)
            {
                lock (lk) { if (result != null) return result; }
                bool alive = false;
                foreach (Thread t in threads) if (t.IsAlive) alive = true;
                if (!alive) break;
                Thread.Sleep(100);
            }
            lock (lk) { return result ?? (wrongCode ? "CODE" : null); }
        }

        /// 1 = connecté, 2 = le serveur répond mais refuse la clé, 0 = pas de réponse
        static int Ping(string host, string key)
        {
            try
            {
                HttpWebRequest r = (HttpWebRequest)WebRequest.Create("http://" + host + "/api/ping");
                r.Timeout = 8000;
                r.ReadWriteTimeout = 8000;
                r.Headers["X-Code"] = key;
                r.Proxy = null;
                using (HttpWebResponse resp = (HttpWebResponse)r.GetResponse())
                using (StreamReader sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                {
                    var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(sr.ReadToEnd());
                    if (d == null || !d.ContainsKey("app")) return 0;
                    return d.ContainsKey("ok") && d["ok"] is bool && (bool)d["ok"] ? 1 : 2;
                }
            }
            catch { return 0; }
        }

        /// ouvre FLIXORA dans sa propre fenêtre (Edge en mode application, sans barre d'adresse)
        static bool OpenWindow(string url)
        {
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string profile = Path.Combine(local, "FLIXORA", "Fenetre");
            string[] candidates = {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Microsoft\Edge\Application\msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Microsoft\Edge\Application\msedge.exe"),
                Path.Combine(local, @"Microsoft\Edge\Application\msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Google\Chrome\Application\chrome.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Google\Chrome\Application\chrome.exe"),
                Path.Combine(local, @"Google\Chrome\Application\chrome.exe"),
            };
            foreach (string exe in candidates)
            {
                if (!File.Exists(exe)) continue;
                try
                {
                    Directory.CreateDirectory(profile);
                    ProcessStartInfo psi = new ProcessStartInfo(exe,
                        "--app=\"" + url + "\" --user-data-dir=\"" + profile + "\" --start-maximized --no-first-run " +
                        "--no-default-browser-check --autoplay-policy=no-user-gesture-required --disable-features=Translate");
                    psi.UseShellExecute = false;
                    Process.Start(psi);
                    return true;
                }
                catch { }
            }
            try { Process.Start(url); return true; } catch { return false; }
        }
    }
}

// FLIXORA pour PC : se connecte au serveur FLIXORA avec un code d'invitation,
// puis affiche l'interface (façon Netflix) DANS cette appli : pas de navigateur, pas de lien.
// Le moteur d'affichage est WebView2, déjà présent dans Windows 10/11 ; ses 3 fichiers sont
// rangés dans FLIXORA.exe et sortis dans %LOCALAPPDATA%\FLIXORA au premier lancement.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Reflection;
using System.Runtime.InteropServices;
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
        static void Main(string[] args)
        {
            try { ServicePointManager.SecurityProtocol |= (SecurityProtocolType)3072; } catch { }   // TLS 1.2 pour l'adresse https
            if (Array.IndexOf(args, "--update") >= 0) return;    // ancienne tâche Windows (retirée) : ne fait plus rien
            Updater.Start();
            Engine.Prepare();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
        }
    }

    /// <summary>
    /// Plus de mise à jour automatique du .exe (Windows Defender la prenait pour un virus : tâche planifiée +
    /// programme qui se remplace lui-même). Tout ce qu'on voit vient de FLIXORA Server, qui se met à jour seul.
    /// S'il faut un jour un nouveau .exe, on le dit simplement, avec un bouton vers la page de téléchargement.
    /// </summary>
    static class Updater
    {
        public const int BUILD = 0;            // remplacé par le numéro de version au moment de la construction
        public const int EXE_VER = 6;          // à augmenter seulement quand ce fichier .cs change vraiment
        const string VER_URL = "https://raw.githubusercontent.com/matheo7-frz/FLIXORA/main/pc/client/version.txt";
        public const string PAGE = "https://github.com/matheo7-frz/FLIXORA/releases/latest";

        static string Me { get { return Assembly.GetExecutingAssembly().Location; } }

        public static void Start()
        {
            try { if (File.Exists(Me + ".old")) File.Delete(Me + ".old"); } catch { }      // restes de l'ancienne méthode
        }

        /// <summary>vrai si un .exe plus récent existe (lecture d'un petit fichier texte, rien n'est téléchargé ni remplacé)</summary>
        public static bool NewerExists()
        {
            try
            {
                using (var wc = new WebClient())
                {
                    wc.Headers[HttpRequestHeader.UserAgent] = "FLIXORA";
                    int n;
                    return int.TryParse(wc.DownloadString(VER_URL).Trim(), out n) && n > EXE_VER;
                }
            }
            catch { return false; }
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
            RED = Color.White,   // noir et blanc, comme le logo
            TXT = Color.FromArgb(242, 242, 243), DIM = Color.FromArgb(161, 161, 170);

        Label status, title;
        TextBox codeBox;
        Button mainBtn, otherBtn, tsBtn, dcBtn, mailBtn;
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
            ClientSize = new Size(520, 500);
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
            codeBox.SetBounds(60, 262, 400, 28);
            codeBox.KeyDown += delegate (object s, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; OnMain(); } };
            Controls.Add(codeBox);

            dcBtn = MakeButton("Se connecter avec Discord", true);
            dcBtn.BackColor = Color.FromArgb(88, 101, 242);
            dcBtn.SetBounds(60, 206, 400, 44);
            dcBtn.Click += delegate { DiscordConnect(); };
            Controls.Add(dcBtn);

            mailBtn = MakeButton("Se connecter avec un e-mail", false);
            mailBtn.BackColor = Color.Black;
            mailBtn.ForeColor = Color.White;
            mailBtn.FlatAppearance.BorderSize = 1;
            mailBtn.FlatAppearance.BorderColor = Color.White;
            mailBtn.Font = new Font("Segoe UI Semibold", 10.5f);
            mailBtn.SetBounds(60, 258, 400, 40);
            mailBtn.Click += delegate { MailConnect(); };
            Controls.Add(mailBtn);

            status = new Label();
            status.ForeColor = DIM;
            status.TextAlign = ContentAlignment.MiddleCenter;
            status.SetBounds(30, 302, 460, 48);
            Controls.Add(status);

            mainBtn = MakeButton("Se connecter", true);
            mainBtn.SetBounds(60, 352, 400, 40);
            mainBtn.Click += delegate { OnMain(); };
            Controls.Add(mainBtn);

            tsBtn = MakeButton("", false);
            tsBtn.SetBounds(60, 402, 400, 34);
            tsBtn.BackColor = PANEL;
            tsBtn.ForeColor = TXT;
            tsBtn.Click += delegate { OpenTailscale(); };
            tsBtn.Visible = false;               // Tailscale n'est plus nécessaire (Cloudflare + Discord)
            Controls.Add(tsBtn);
            RefreshTsButton();

            otherBtn = MakeButton("Se connecter avec un autre compte", false);
            otherBtn.SetBounds(60, 446, 400, 32);
            otherBtn.Click += delegate { Config.Forget(); cfg = null; ShowCodeScreen(""); };
            Controls.Add(otherBtn);

            cfg = Config.Load();
            // ancienne connexion par clé : on l'oublie, tout le monde se connecte avec Discord
            if (cfg != null && (cfg.Key == null || !(cfg.Key.StartsWith("dc:") || cfg.Key.StartsWith("ml:")))) { Config.Forget(); cfg = null; }
            if (cfg == null) ShowCodeScreen("");
            else Shown += delegate { Connect(); };
            Shown += delegate
            {
                new Thread(delegate ()
                {
                    if (!Updater.NewerExists()) return;
                    try
                    {
                        BeginInvoke((Action)delegate
                        {
                            if (MessageBox.Show(this, "Une nouvelle version de FLIXORA.exe est disponible.\n\nOuvrir la page pour la télécharger ?",
                                "FLIXORA", MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes)
                                try { Process.Start(Updater.PAGE); } catch { }
                        });
                    }
                    catch { }
                }) { IsBackground = true }.Start();
            };
        }

        /// Tailscale : pour regarder quand on n'habite pas chez la personne qui a le serveur
        static string TailscaleExe()
        {
            string[] c = {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Tailscale\tailscale-ipn.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Tailscale\tailscale-ipn.exe") };
            foreach (string x in c) if (File.Exists(x)) return x;
            return null;
        }

        void RefreshTsButton()
        {
            tsBtn.Visible = false;
        }

        void OpenTailscale()
        {
            string exe = TailscaleExe();
            try
            {
                if (exe != null) Process.Start(exe);
                else
                {
                    Process.Start("https://tailscale.com/download/windows");
                    MessageBox.Show(this,
                        "Pour regarder depuis chez toi :\n\n" +
                        "1. Installe Tailscale (la page vient de s'ouvrir) et crée un compte gratuit.\n" +
                        "2. Donne ton adresse e-mail Tailscale à la personne qui t'a invité : elle partage son PC avec toi.\n" +
                        "3. Accepte le partage (lien reçu par e-mail), laisse Tailscale connecté.\n" +
                        "4. Reviens ici et clique sur « Réessayer ».",
                        "FLIXORA · Regarder à distance", MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
            }
            catch { }
            RefreshTsButton();
        }

        Button MakeButton(string text, bool primary)
        {
            Button b = new Button();
            b.Text = text;
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderSize = 0;
            b.BackColor = primary ? RED : BG;
            b.ForeColor = primary ? Color.Black : DIM;
            b.Font = new Font("Segoe UI Semibold", primary ? 11f : 9f);
            b.Cursor = Cursors.Hand;
            return b;
        }

        void ShowCodeScreen(string msg)
        {
            // une seule façon d'entrer : Discord (plus de clés ni de codes)
            title.Text = "Connecte-toi avec Discord ou avec un e-mail\n(accepté sur le serveur Discord FLIXORA, ou par le propriétaire)";
            dcBtn.Visible = true;
            mailBtn.Visible = true;
            codeBox.Visible = false;
            codeBox.Text = "";
            otherBtn.Visible = false;
            mainBtn.Visible = false;
            SetStatus(msg, msg != "");
            dcBtn.Focus();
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

        /// connexion avec Discord : le bot FLIXORA vérifie que tu as été accepté et donne l'adresse du PC (plus de code)
        void DiscordConnect()
        {
            if (busy) return;
            busy = true;
            SetStatus("Ouverture de Discord…", false);
            DiscordWindow.Ask(this, delegate (string token)
            {
                if (string.IsNullOrEmpty(token)) { busy = false; SetStatus("Connexion Discord annulée.", true); return; }
                SetStatus("Vérification de ton accès…", false);
                Thread t = new Thread(delegate ()
                {
                    string err = null; Config c = null;
                    try
                    {
                        string bot = CloudBot();
                        if (bot == "") throw new Exception("Le bot FLIXORA n'est pas encore en ligne. Demande un code d'invitation.");
                        HttpWebRequest r = (HttpWebRequest)WebRequest.Create(bot.TrimEnd('/') + "/api/connect");
                        r.Method = "POST"; r.ContentType = "application/json"; r.Timeout = 15000;
                        byte[] body = Encoding.UTF8.GetBytes("{\"token\":\"" + token + "\"}");
                        using (Stream st = r.GetRequestStream()) st.Write(body, 0, body.Length);
                        string txt;
                        try { using (var resp = (HttpWebResponse)r.GetResponse()) using (var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8)) txt = sr.ReadToEnd(); }
                        catch (WebException we) { if (we.Response == null) throw; using (var sr = new StreamReader(we.Response.GetResponseStream(), Encoding.UTF8)) txt = sr.ReadToEnd(); }
                        var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(txt);
                        if (d.ContainsKey("error")) throw new Exception(Convert.ToString(d["error"]));
                        c = new Config();
                        c.Key = Convert.ToString(d["code"]);
                        c.Name = d.ContainsKey("name") ? Convert.ToString(d["name"]) : "PC";
                        c.Who = d.ContainsKey("user") ? Convert.ToString(d["user"]) : "";
                        if (d.ContainsKey("hosts") && d["hosts"] is IEnumerable)
                            foreach (object h in (IEnumerable)d["hosts"]) c.Hosts.Add(Convert.ToString(h));
                        if (c.Hosts.Count == 0) throw new Exception("Le PC FLIXORA n'a pas encore donné son adresse au bot. Réessaie dans quelques minutes.");
                    }
                    catch (Exception ex) { err = ex.Message; }
                    BeginInvoke((MethodInvoker)delegate
                    {
                        busy = false;
                        if (err != null) { SetStatus(err, true); return; }
                        cfg = c; cfg.Save(); Connect();
                    });
                });
                t.IsBackground = true;
                t.Start();
            });
        }

        /// connexion avec un e-mail et un mot de passe : le PC FLIXORA vérifie, le propriétaire accepte les nouveaux comptes
        void MailConnect()
        {
            if (busy) return;
            MailWindow.Ask(this, delegate (bool reg, string email, string pass, string name)
            {
                busy = true;
                SetStatus(reg ? "Création du compte…" : "Connexion…", false);
                Thread t = new Thread(delegate ()
                {
                    string err = null, info = null; Config c = null;
                    try
                    {
                        List<string> list = new List<string>();
                        string web = CloudPc();
                        if (web != "") list.Add(web);
                        if (list.Count == 0) throw new Exception("Le PC FLIXORA est éteint pour le moment. Réessaie plus tard.");
                        var js = new JavaScriptSerializer();
                        string body = js.Serialize(new Dictionary<string, string> { { "email", email }, { "pass", pass }, { "name", name } });
                        Dictionary<string, object> d = null;
                        foreach (string u in list)
                        {
                            try
                            {
                                HttpWebRequest r = (HttpWebRequest)WebRequest.Create(u.TrimEnd('/') + "/api/mail/" + (reg ? "register" : "login"));
                                r.Method = "POST"; r.ContentType = "application/json"; r.Timeout = 15000;
                                byte[] b = Encoding.UTF8.GetBytes(body);
                                using (Stream st = r.GetRequestStream()) st.Write(b, 0, b.Length);
                                string txt;
                                try { using (var resp = (HttpWebResponse)r.GetResponse()) using (var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8)) txt = sr.ReadToEnd(); }
                                catch (WebException we) { if (we.Response == null) throw; using (var sr = new StreamReader(we.Response.GetResponseStream(), Encoding.UTF8)) txt = sr.ReadToEnd(); }
                                d = js.Deserialize<Dictionary<string, object>>(txt);
                                break;
                            }
                            catch { }
                        }
                        if (d == null) throw new Exception("Le PC FLIXORA ne répond pas. Réessaie plus tard.");
                        if (d.ContainsKey("error")) throw new Exception(Convert.ToString(d["error"]));
                        if (d.ContainsKey("wait")) info = "Compte créé ! Le propriétaire de FLIXORA doit maintenant l'accepter.\nReviens te connecter un peu plus tard.";
                        else
                        {
                            c = new Config();
                            c.Key = Convert.ToString(d["code"]);
                            c.Name = d.ContainsKey("srv") ? Convert.ToString(d["srv"]) : "PC";
                            c.Who = d.ContainsKey("name") ? Convert.ToString(d["name"]) : "";
                            c.Hosts.Add(list[0]);
                            if (d.ContainsKey("hosts") && d["hosts"] is IEnumerable)
                                foreach (object h in (IEnumerable)d["hosts"]) { string hs = Convert.ToString(h); if (!c.Hosts.Contains(hs)) c.Hosts.Add(hs); }
                        }
                    }
                    catch (Exception ex) { err = ex.Message; }
                    BeginInvoke((MethodInvoker)delegate
                    {
                        busy = false;
                        if (err != null) { SetStatus(err, true); return; }
                        if (info != null) { SetStatus(info, false); return; }
                        cfg = c; cfg.Save(); Connect();
                    });
                });
                t.IsBackground = true;
                t.Start();
            });
        }

        /// adresse du bot FLIXORA sur le cloud (fichier cloud.json du dépôt GitHub)
        static string CloudBot()
        {
            try
            {
                var r = (HttpWebRequest)WebRequest.Create("https://raw.githubusercontent.com/matheo7-frz/FLIXORA/main/cloud.json?t=" + DateTime.Now.Ticks);
                r.Timeout = 10000;
                using (var resp = r.GetResponse()) using (var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                {
                    var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(sr.ReadToEnd());
                    return d.ContainsKey("bot") ? Convert.ToString(d["bot"]) : "";
                }
            }
            catch { return ""; }
        }

        void Connect()
        {
            if (cfg == null) { ShowCodeScreen(""); return; }
            busy = true;
            codeBox.Visible = false;
            dcBtn.Visible = false;
            mailBtn.Visible = false;
            otherBtn.Visible = false;
            mainBtn.Visible = true;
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
                RefreshTsButton();
                SetStatus(TailscaleExe() == null
                    ? "Serveur introuvable. Le PC de " + c.Name + " est peut-être éteint, ou FLIXORA Server est fermé."
                    : "Serveur introuvable. Le PC de " + c.Name + " est peut-être éteint, ou FLIXORA Server est fermé.", true);
                mainBtn.Text = "Réessayer";
                mainBtn.Enabled = true;
                otherBtn.Visible = true;
                return;
            }
            if (host == "CODE")
            {
                Config.Forget();
                cfg = null;
                ShowCodeScreen(c.Key.StartsWith("ml:") ? "Ton compte e-mail n'a plus accès. Reconnecte-toi." : "Connecte-toi avec Discord : les anciennes clés ne marchent plus.");
                return;
            }
            // le serveur peut annoncer de nouvelles adresses : on garde la bonne en premier
            c.Hosts.Remove(host);
            c.Hosts.Insert(0, host);
            c.Save();
            SetStatus("Ouverture de FLIXORA…", false);
            string url = Url(host) + "/app?k=" + Uri.EscapeDataString(c.Key);
            if (c.Who != "") url += "&n=" + Uri.EscapeDataString(c.Who);
            // 1) la vraie fenêtre FLIXORA ; 2) si le moteur Windows manque, l'ancienne méthode (Edge sans barre d'adresse)
            if (Engine.Ready)
            {
                try
                {
                    Form w = Engine.CreateWindow(url, Icon);
                    w.FormClosed += delegate { Application.Exit(); };
                    Hide();
                    w.Show();
                    return;
                }
                catch { }
            }
            if (OpenWindow(url)) { Close(); return; }
            mainBtn.Text = "Réessayer";
            mainBtn.Enabled = true;
            SetStatus("Impossible d'ouvrir la fenêtre FLIXORA (Microsoft Edge est introuvable).", true);
        }

        /// essaie toutes les adresses du serveur en même temps ; renvoie la première qui répond
        /// adresse Internet actuelle du PC FLIXORA (tunnel Cloudflare, elle change à chaque démarrage), donnée par le bot
        static string CloudPc()
        {
            try
            {
                string bot = CloudBot();
                if (bot == "") bot = "https://flixora-bot-discord.vercel.app";
                var r = (HttpWebRequest)WebRequest.Create(bot.TrimEnd('/') + "/api/where?t=" + DateTime.Now.Ticks);
                r.Timeout = 10000;
                using (var resp = r.GetResponse()) using (var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                {
                    var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(sr.ReadToEnd());
                    string pc = d.ContainsKey("pc") ? Convert.ToString(d["pc"]) : "";
                    return pc.StartsWith("https://") ? pc : "";
                }
            }
            catch { return ""; }
        }

        static string FindHost(Config c)
        {
            string web = CloudPc();
            if (web != "" && !c.Hosts.Contains(web)) c.Hosts.Add(web);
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

        /// « 192.168.1.20:8787 » → http://… ; l'adresse Internet (https://….ts.net) telle quelle
        static string Url(string host) { return host.StartsWith("http://") || host.StartsWith("https://") ? host.TrimEnd('/') : "http://" + host; }

        /// 1 = connecté, 2 = le serveur répond mais refuse la clé, 0 = pas de réponse
        static int Ping(string host, string key)
        {
            try
            {
                HttpWebRequest r = (HttpWebRequest)WebRequest.Create(Url(host) + "/api/ping");
                r.Timeout = 8000;
                r.ReadWriteTimeout = 8000;
                r.Headers["X-Code"] = key;
                r.Headers["X-Device"] = "PC";           // le serveur affiche « PC de … », pas « téléphone »
                r.Headers["X-Phone"] = "PC Windows";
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

    /// prépare le moteur d'affichage rangé dans FLIXORA.exe
    static class Engine
    {
        public static bool Ready;
        static string dir;

        [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern IntPtr LoadLibrary(string path);

        public static void Prepare()
        {
            try
            {
                Assembly me = Assembly.GetExecutingAssembly();
                string stamp = File.GetLastWriteTimeUtc(me.Location).Ticks.ToString();
                dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "FLIXORA", "moteur", stamp);
                Directory.CreateDirectory(dir);
                // les anciennes versions du moteur (une par mise à jour) prenaient de la place sur le PC : on les efface
                try
                {
                    foreach (string old in Directory.GetDirectories(Path.GetDirectoryName(dir)))
                        if (!string.Equals(old, dir, StringComparison.OrdinalIgnoreCase))
                            try { Directory.Delete(old, true); } catch { }
                }
                catch { }
                string[,] files = { { "wv2.core", "Microsoft.Web.WebView2.Core.dll" },
                                    { "wv2.winforms", "Microsoft.Web.WebView2.WinForms.dll" },
                                    { "wv2.loader", "WebView2Loader.dll" } };
                for (int i = 0; i < files.GetLength(0); i++)
                {
                    string target = Path.Combine(dir, files[i, 1]);
                    using (Stream res = me.GetManifestResourceStream(files[i, 0]))
                    {
                        if (res == null) return;                     // FLIXORA.exe construit sans le moteur
                        if (File.Exists(target) && new FileInfo(target).Length == res.Length) continue;
                        using (FileStream f = File.Create(target)) res.CopyTo(f);
                    }
                }
                if (LoadLibrary(Path.Combine(dir, "WebView2Loader.dll")) == IntPtr.Zero) return;
                AppDomain.CurrentDomain.AssemblyResolve += delegate (object s, ResolveEventArgs e)
                {
                    string n = new AssemblyName(e.Name).Name;
                    string p = Path.Combine(dir, n + ".dll");
                    return (n.StartsWith("Microsoft.Web.WebView2") && File.Exists(p)) ? Assembly.LoadFrom(p) : null;
                };
                Ready = true;
            }
            catch { Ready = false; }
        }

        public static string DataDir
        {
            get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "FLIXORA", "Appli"); }
        }

        // méthode à part : les types du moteur ne sont chargés qu'ici, après Prepare()
        [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
        public static Form CreateWindow(string url, Icon icon)
        {
            return new AppWindow(url, icon);
        }
    }

    /// la fenêtre FLIXORA : l'appli affichée directement, sans barre d'adresse ni navigateur
    /// la vraie page de connexion Discord, dans une petite fenêtre ; renvoie le jeton (ou "" si annulé)
    static class DiscordWindow
    {
        public const string Client = "1577735928166748383";
        public const string Redirect = "https://flixora.app/discord";

        public static void Ask(Form owner, Action<string> done)
        {
            Form f = new Form();
            f.Text = "Connexion avec Discord";
            f.Size = new Size(540, 800);
            f.StartPosition = FormStartPosition.CenterParent;
            f.BackColor = Color.Black;
            if (owner != null && owner.Icon != null) f.Icon = owner.Icon;
            var w = new Microsoft.Web.WebView2.WinForms.WebView2();
            w.Dock = DockStyle.Fill;
            w.DefaultBackgroundColor = Color.Black;
            f.Controls.Add(w);
            string token = null;
            f.Shown += async delegate
            {
                try
                {
                    Directory.CreateDirectory(Engine.DataDir);
                    var env = await Microsoft.Web.WebView2.Core.CoreWebView2Environment.CreateAsync(null, Engine.DataDir,
                        new Microsoft.Web.WebView2.Core.CoreWebView2EnvironmentOptions("--disk-cache-size=104857600"));
                    await w.EnsureCoreWebView2Async(env);
                    w.CoreWebView2.NavigationStarting += delegate (object s2, Microsoft.Web.WebView2.Core.CoreWebView2NavigationStartingEventArgs e2)
                    {
                        if (e2.Uri == null || !e2.Uri.StartsWith(Redirect)) return;
                        e2.Cancel = true;
                        var mt = System.Text.RegularExpressions.Regex.Match(e2.Uri, "access_token=([A-Za-z0-9._-]+)");
                        token = mt.Success ? mt.Groups[1].Value : "";
                        f.Close();
                    };
                    w.CoreWebView2.Navigate("https://discord.com/oauth2/authorize?client_id=" + Client +
                        "&response_type=token&scope=identify&redirect_uri=" + Uri.EscapeDataString(Redirect));
                }
                catch { f.Close(); }
            };
            f.FormClosed += delegate { done(token ?? ""); };
            f.Show(owner);
        }
    }

    /// petite fenêtre « Se connecter avec un e-mail » / « Créer un compte »
    class MailWindow : Form
    {
        public delegate void Done(bool reg, string email, string pass, string name);
        static readonly Color BG = Color.FromArgb(14, 14, 16), PANEL = Color.FromArgb(28, 28, 32), DIM = Color.FromArgb(150, 150, 155);
        static readonly System.Text.RegularExpressions.Regex MAIL = new System.Text.RegularExpressions.Regex(
            @"^[a-z0-9](?:[a-z0-9._%+-]{0,62}[a-z0-9])?@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$");
        TextBox name, email, pass, pass2;
        Label nameL, pass2L, err, hint;
        Button go, swap;
        bool reg;
        Done done;

        public static void Ask(Form owner, Done d) { var w = new MailWindow(); w.done = d; w.ShowDialog(owner); }

        TextBox Field(string label, int y, out Label l, bool pw)
        {
            l = new Label(); l.Text = label; l.ForeColor = DIM; l.SetBounds(30, y, 340, 18); Controls.Add(l);
            var t = new TextBox(); t.BackColor = PANEL; t.ForeColor = Color.White; t.BorderStyle = BorderStyle.FixedSingle;
            t.Font = new Font("Segoe UI", 11f); t.SetBounds(30, y + 20, 340, 28); if (pw) t.UseSystemPasswordChar = true;
            t.KeyDown += delegate (object s, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; Submit(); } };
            Controls.Add(t); return t;
        }

        MailWindow()
        {
            Text = "FLIXORA · E-mail"; BackColor = BG; ForeColor = Color.White; Font = new Font("Segoe UI", 10f);
            FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; StartPosition = FormStartPosition.CenterParent;
            ClientSize = new Size(400, 420);
            Label l;
            name = Field("Pseudo", 20, out nameL, false);
            email = Field("Adresse e-mail", 76, out l, false);
            pass = Field("Mot de passe", 132, out l, true);
            pass2 = Field("Retape le mot de passe", 188, out pass2L, true);
            hint = new Label(); hint.ForeColor = DIM; hint.SetBounds(30, 244, 340, 36);
            hint.Text = "8 caractères ou plus, avec au moins une lettre et un chiffre.\nLe propriétaire de FLIXORA doit accepter ton compte.";
            Controls.Add(hint);
            err = new Label(); err.ForeColor = Color.FromArgb(255, 93, 93); err.SetBounds(30, 282, 340, 36); Controls.Add(err);
            go = new Button(); go.FlatStyle = FlatStyle.Flat; go.BackColor = Color.White; go.ForeColor = Color.Black;
            go.Font = new Font("Segoe UI Semibold", 11f); go.SetBounds(30, 322, 340, 40); go.Click += delegate { Submit(); }; Controls.Add(go);
            swap = new Button(); swap.FlatStyle = FlatStyle.Flat; swap.FlatAppearance.BorderSize = 0; swap.BackColor = BG; swap.ForeColor = DIM;
            swap.SetBounds(30, 370, 340, 30); swap.Click += delegate { SetMode(!reg); }; Controls.Add(swap);
            SetMode(false);
        }

        void SetMode(bool r)
        {
            reg = r;
            nameL.Visible = name.Visible = pass2L.Visible = pass2.Visible = hint.Visible = r;
            go.Text = r ? "Créer mon compte" : "Se connecter";
            swap.Text = r ? "J'ai déjà un compte : me connecter" : "Pas encore de compte ? En créer un";
            err.Text = "";
            (r ? name : email).Focus();
        }

        void Submit()
        {
            string e = email.Text.Trim().ToLowerInvariant(), p = pass.Text;
            if (!MAIL.IsMatch(e) || e.Contains("..")) { err.Text = "Cette adresse e-mail n'est pas valable (exemple : prenom@gmail.com)."; email.Focus(); return; }
            if (reg)
            {
                if (p.Length < 8 || !System.Text.RegularExpressions.Regex.IsMatch(p, "[A-Za-z]") || !System.Text.RegularExpressions.Regex.IsMatch(p, "[0-9]"))
                { err.Text = "Mot de passe : 8 caractères ou plus, avec au moins une lettre et un chiffre."; pass.Focus(); return; }
                if (p != pass2.Text) { err.Text = "Les deux mots de passe ne sont pas pareils."; pass2.Focus(); return; }
            }
            else if (p == "") { err.Text = "Mets ton mot de passe."; pass.Focus(); return; }
            Close();
            done(reg, e, p, name.Text.Trim());
        }
    }

    class AppWindow : Form
    {
        readonly Microsoft.Web.WebView2.WinForms.WebView2 web;
        readonly string url;
        bool full;
        FormWindowState oldState;
        Label wait;

        public AppWindow(string url, Icon icon)
        {
            this.url = url;
            Text = "FLIXORA";
            BackColor = Color.Black;
            if (icon != null) Icon = icon;
            StartPosition = FormStartPosition.CenterScreen;
            Size = new Size(1280, 760);
            MinimumSize = new Size(640, 420);
            WindowState = FormWindowState.Maximized;

            wait = new Label();
            wait.Text = "FLIXORA";
            wait.ForeColor = Color.White;
            wait.BackColor = Color.Black;
            wait.Font = new Font("Segoe UI", 34f, FontStyle.Bold);
            wait.TextAlign = ContentAlignment.MiddleCenter;
            wait.Dock = DockStyle.Fill;

            web = new Microsoft.Web.WebView2.WinForms.WebView2();
            web.Dock = DockStyle.Fill;
            web.DefaultBackgroundColor = Color.Black;
            web.Visible = false;
            Controls.Add(web);
            Controls.Add(wait);
            Load += delegate { Start(); };
        }

        async void Start()
        {
            try
            {
                Directory.CreateDirectory(Engine.DataDir);
                var env = await Microsoft.Web.WebView2.Core.CoreWebView2Environment.CreateAsync(null, Engine.DataDir,
                    new Microsoft.Web.WebView2.Core.CoreWebView2EnvironmentOptions("--autoplay-policy=no-user-gesture-required --disk-cache-size=104857600"));
                await web.EnsureCoreWebView2Async(env);
                var core = web.CoreWebView2;
                core.Settings.AreDevToolsEnabled = false;
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.AreDefaultContextMenusEnabled = false;
                core.Settings.IsPasswordAutosaveEnabled = false;
                core.Settings.IsGeneralAutofillEnabled = false;
                core.DocumentTitleChanged += delegate { Text = "FLIXORA"; };
                core.ContainsFullScreenElementChanged += delegate { SetFull(core.ContainsFullScreenElement); };
                core.WebMessageReceived += delegate (object s, Microsoft.Web.WebView2.Core.CoreWebView2WebMessageReceivedEventArgs e)
                {
                    string m = e.TryGetWebMessageAsString();
                    if (m == "discord") DiscordLogin(core);
                    else if (m == "f11") SetFull(!full);
                    else if (m == "esc" && full) SetFull(false);
                };
                // F11 = plein écran, Échap = sortir du plein écran
                await core.AddScriptToExecuteOnDocumentCreatedAsync(
                    "document.addEventListener('keydown',function(e){" +
                    "if(e.key==='F11'){e.preventDefault();chrome.webview.postMessage('f11');}" +
                    "else if(e.key==='Escape'&&!document.fullscreenElement){chrome.webview.postMessage('esc');}},true);");
                core.NavigationCompleted += delegate { wait.Visible = false; web.Visible = true; };
                core.Navigate(url);
            }
            catch (Exception ex)
            {
                wait.Font = new Font("Segoe UI", 12f);
                wait.ForeColor = Color.FromArgb(242, 242, 243);
                wait.Text = "FLIXORA n'a pas pu s'afficher.\n\nMets Windows à jour (le moteur d'affichage Microsoft Edge WebView2 manque),\npuis relance FLIXORA.\n\n" + ex.Message;
            }
        }

        const string DiscordClient = "1577735928166748383";
        const string DiscordRedirect = "https://flixora.app/discord";
        bool dcOpen;

        /// connexion Discord : la page officielle de Discord, dans une petite fenêtre (même méthode que l'appli Android)
        void DiscordLogin(Microsoft.Web.WebView2.Core.CoreWebView2 main)
        {
            if (dcOpen) return;
            dcOpen = true;
            Form f = new Form();
            f.Text = "Connexion avec Discord";
            f.Size = new Size(540, 800);
            f.StartPosition = FormStartPosition.CenterParent;
            f.BackColor = Color.Black;
            if (Icon != null) f.Icon = Icon;
            var w = new Microsoft.Web.WebView2.WinForms.WebView2();
            w.Dock = DockStyle.Fill;
            w.DefaultBackgroundColor = Color.Black;
            f.Controls.Add(w);
            string token = null;
            f.Shown += async delegate
            {
                try
                {
                    await w.EnsureCoreWebView2Async(main.Environment);
                    w.CoreWebView2.NavigationStarting += delegate (object s2, Microsoft.Web.WebView2.Core.CoreWebView2NavigationStartingEventArgs e2)
                    {
                        if (e2.Uri == null || !e2.Uri.StartsWith(DiscordRedirect)) return;
                        e2.Cancel = true;
                        var mt = System.Text.RegularExpressions.Regex.Match(e2.Uri, "access_token=([A-Za-z0-9._-]+)");
                        token = mt.Success ? mt.Groups[1].Value : "";
                        f.Close();
                    };
                    w.CoreWebView2.Navigate("https://discord.com/oauth2/authorize?client_id=" + DiscordClient +
                        "&response_type=token&scope=identify&redirect_uri=" + Uri.EscapeDataString(DiscordRedirect));
                }
                catch { f.Close(); }
            };
            f.FormClosed += delegate
            {
                dcOpen = false;
                main.ExecuteScriptAsync("window.__dcToken && window.__dcToken('" + (token ?? "") + "')");
            };
            f.Show(this);
        }

        void SetFull(bool on)
        {
            if (on == full) return;
            full = on;
            if (on)
            {
                oldState = WindowState;
                FormBorderStyle = FormBorderStyle.None;
                WindowState = FormWindowState.Normal;      // nécessaire pour recouvrir la barre des tâches
                WindowState = FormWindowState.Maximized;
            }
            else
            {
                FormBorderStyle = FormBorderStyle.Sizable;
                WindowState = oldState == FormWindowState.Minimized ? FormWindowState.Maximized : oldState;
            }
        }
    }
}

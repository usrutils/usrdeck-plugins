# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Signs in files that a person should know about. Read by check.py.

They find what is known and written openly. Somebody who wants to hide something can get around
every one of them, so they help a reviewer and do not replace one.
"""

import re

PY = {".py", ".pyw"}
JS = {".js", ".mjs", ".cjs", ".ts", ".html", ".htm", ".svg"}
SHELL = {".sh", ".bash", ".zsh", ".fish"}


def rule(name, level, pattern, message, only=None):
    return name, level, re.compile(pattern), message, only


CODE = [
    # Code that makes code
    rule("runs-text", "error", r"(?<![\w.])(?:eval|exec)\s*\(",
         "runs text as code. Write the code itself", PY),
    rule("runs-text", "error",
         r"(?<![\w.])eval\s*\(|(?:window|globalThis|self)\s*\.\s*eval\b|\bnew\s+Function\b|"
         r"(?<![\w.])Function\s*\(|\bset(?:Timeout|Interval)\s*\(\s*[\"'`]",
         "runs text as code. Write the code itself", JS),
    rule("runs-text", "error", r"(?i)\beval\s+[\"'$`]|\biex\b|Invoke-Expression|-enc(?:odedcommand)?\s+[A-Za-z0-9+/=]{16}",
         "runs text as code. Write the code itself", SHELL | {".ps1", ".bat", ".cmd", ".py", ".js"}),
    rule("hides-names", "look",
         r"__builtins__|__import__\s*\(|\bimportlib\b|\bgetattr\s*\(\s*(?:os|sys|subprocess|builtins)\b|"
         r"(?<![\w.])compile\s*\(|\bglobals\s*\(\s*\)\s*\[|\b(?:marshal|pickle)\.loads?\b",
         "looks up code by name or loads code from data", PY),
    rule("decodes", "look",
         r"\bb64decode\b|\bbase64\s+(?:-d|--decode)|\batob\s*\(|fromCharCode|\bunhexlify\b|"
         r"bytes\.fromhex|\bcodecs\.decode\b|FromBase64String|\bzlib\.decompress\b|\bunescape\s*\(",
         "decodes hidden or packed data. Say in the entry what it is"),
    rule("packed", "error", r"\b_0x[0-9a-f]{4,}\b|eval\(function\(p,a,c,k",
         "is obfuscated. Send the source as you wrote it"),
    # Code from somewhere else
    rule("loads-code", "error",
         r"(?i)<script[^>]+src\s*=\s*[\"']?\s*(?:https?:)?//|\bimportScripts\s*\(|"
         r"\bimport\s*(?:\(|[^;\n]*?from)?\s*[\"'`]https?://",
         "loads code from the internet. Put the file into the plugin", JS),
    rule("loads-page", "look", r"(?i)<(?:iframe|embed|object|frame)\b",
         "shows another page inside", JS),
    rule("downloads-and-runs", "error",
         r"(?i)\b(?:curl|wget)\b[^\n|;&]*\|\s*(?:sudo\s+)?(?:ba|z|da|k)?sh\b|"
         r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:python\d?|node|perl)\b|"
         r"DownloadString|DownloadFile|\bcertutil\b[^\n]*urlcache|\bbitsadmin\b|\bmshta\b|"
         r"\bregsvr32\b|\brundll32\b",
         "downloads something and runs it"),
    rule("installs", "error",
         r"\b(?:pip3?|npm|pnpm|yarn|cargo|gem|go|apt(?:-get)?|dnf|pacman|winget|choco|scoop|brew)"
         r"[\"',\s]+(?:install|add|-S)\b",
         "installs other software. Name what it needs in the entry instead"),
    # Programs
    rule("starts-programs", "look",
         r"\bsubprocess\b|\bos\.(?:system|popen|exec\w*|spawn\w*|startfile)\b|\bpty\.spawn\b|"
         r"\bchild_process\b|\bCommand::new\b|\bexec\.Command\b|\bProcessBuilder\b|"
         r"\bcreate_subprocess_\w+\b|usrdeck\.run\w*\s*\(",
         "starts other programs. Look at which ones and with what"),
    rule("uses-a-shell", "look", r"\bshell\s*[=:]\s*[Tt]rue\b|\bos\.system\b|[\"'](?:ba)?sh[\"']\s*,\s*[\"']-c",
         "gives a line to a shell. A name with special characters can become a command there"),
    rule("wants-admin", "error", r"\bsudo\s|\bpkexec\b|\bdoas\s|(?i:runas\b.*?(?:/user|verb)|-Verb\s+RunAs)",
         "asks for the rights of the administrator"),
    # Damage
    rule("destroys", "error",
         r"\brm\s+-\w*[rf]\w*\s+(?:--no-preserve-root\s+)?[\"']?(?:/|~|\$HOME|\$\{HOME\}|\*)[\"']?(?:\s|\*|$|[\"')])|"
         r"\bmkfs(?:\.\w+)?\s|\bdd\b[^\n]*\bof=/dev/|(?i:\bvssadmin\b|\bformat\s+[a-z]:|\bcipher\s+/w)|"
         r":\(\)\s*\{\s*:\|:&\s*\};:",
         "deletes a whole folder of the user or a disk"),
    rule("deletes", "look",
         r"\bshutil\.rmtree\b|\bos\.(?:remove|unlink|rmdir|removedirs)\b|\.unlink\s*\(|\brm\s+-|"
         r"\bfs\.(?:rm|unlink|rmdir)\w*\b|\bRemove-Item\b|(?i:\bdel\s+/|\brd\s+/s)|\bremove_dir_all\b",
         "deletes files. Look at which ones"),
    rule("autostart", "error",
         r"(?i)\.config/autostart|systemctl\s+(?:--user\s+)?enable|CurrentVersion\\+Run|\bcrontab\b|"
         r"\bschtasks\b|LaunchAgents|LaunchDaemons|Start Menu\\+Programs\\+Startup|/etc/(?:cron|systemd|init)|"
         r"\.config/systemd|(?<![\w)\]])\.(?:bashrc|bash_profile|zshrc|zprofile|profile)\b(?!\s*[=(.])",
         "starts itself with the computer or changes the shell. usrdeck starts plugins"),
    # Things of the user
    rule("reads-secrets", "error",
         r"(?i)login data\b|\bkey[34]\.db\b|\blogins\.json\b|cookies\.sqlite|\\+Local State\b|"
         r"/Local State\b|\.mozilla/|BraveSoftware|google-chrome/|Chrome\\+User Data|"
         r"\.ssh/|\bid_(?:rsa|ed25519|ecdsa)\b|\.aws/|\.gnupg|\.git-credentials|\.netrc|\.kube/config|"
         r"CryptUnprotectData|\bsecret-tool\b|\bkwallet|\bkeyctl\b|\bwallet\.dat\b|\bmetamask\b|"
         r"\bexodus\.wallet\b|/etc/shadow|/etc/passwd|leveldb|\bgrants\.json\b",
         "reads places where passwords, keys or sign-ins are"),
    rule("reads-usrdeck", "look", r"(?i)(?<!github\.com/)usrutils[/\\]+usrdeck\b|\bUSRDECK_HOME\b",
         "uses the files of usrdeck itself. There are calls for that"),
    rule("watches", "look",
         r"\bpynput\b|\bGetAsyncKeyState\b|\bSetWindowsHookEx|/dev/input\b|\bevdev\b|\bXRecord|"
         r"\bpyperclip\b|\bwl-paste\b|\bxclip\b|\bnavigator\.clipboard\b|\bImageGrab\b|\bgetUserMedia\b|"
         r"\bpyaudio\b|\bsounddevice\b|\barecord\b|\bparecord\b|\bcv2\.VideoCapture\b",
         "can see keys, clipboard, screen, camera or microphone. The user has to know about it"),
    rule("mines", "error",
         r"(?i)stratum\+(?:tcp|ssl)|\bxmrig\b|\bcoinhive\b|\bcryptonight\b|\brandomx\b|\bminerd\b|"
         r"\bnicehash\b|\bcoinimp\b|\bethminer\b",
         "mines crypto currency"),
    rule("wallet", "look", r"\bbc1[a-z0-9]{25,60}\b|\b0x[0-9a-fA-F]{40}\b|\b4[0-9AB][1-9A-HJ-NP-Za-km-z]{93}\b",
         "has the address of a crypto wallet"),
    rule("sends-away", "error",
         r"(?i)discord(?:app)?\.com/api/webhooks|api\.telegram\.org/bot|\bwebhook\.site\b|\btransfer\.sh\b|"
         r"\bngrok\b|\brequestbin\b|\bpipedream\.net\b|\bpastebin\.com/raw\b|\bfile\.io\b|\binteract\.sh\b",
         "talks to a service that is often used to carry data away"),
    rule("plain-address", "look", r"\bhttps?://\d{1,3}(?:\.\d{1,3}){3}\b(?<!127\.0\.0\.1)",
         "talks to a server by its number"),
    rule("low-level", "look", r"\bctypes\b|\bcffi\b|\bmmap\b.*PROT_EXEC|\bVirtualAlloc\b|\bCreateRemoteThread\b|\bptrace\b",
         "calls the system directly"),
    rule("turns-off-protection", "error",
         r"(?i)Set-MpPreference|DisableRealtimeMonitoring|\bufw\s+disable\b|setenforce\s+0|ExecutionPolicy\s+Bypass|"
         r"verify\s*=\s*False|_create_unverified_context|NODE_TLS_REJECT_UNAUTHORIZED|\bcurl\b[^\n]*\s(?:-k|--insecure)\b",
         "turns off a protection"),
    rule("copy-protection", "look", r"(?i)\bwidevine\b|\bdecrypt_?drm\b|\bdedrm\b|\bkeygen\b|\bcrack(?:ed|er)?\b",
         "may get around copy protection"),
]

# Never shown in the output, not even in parts.
SECRETS = [
    rule("secret", "error", pattern, f"has {what}. Take it out and make a new one, because it is public now")
    for what, pattern in [
        ("a private key", r"-----BEGIN [A-Z ]*PRIVATE KEY"),
        ("a token of GitHub", r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}"),
        ("a token of GitLab", r"\bglpat-[A-Za-z0-9_-]{20,}"),
        ("a key of AWS", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        ("a key of Google", r"\bAIza[0-9A-Za-z_-]{35}\b"),
        ("a token of Slack", r"\bxox[abprs]-[0-9A-Za-z-]{10,}"),
        ("a key of Stripe", r"\b[rs]k_live_[0-9A-Za-z]{16,}"),
        ("a token of Discord", r"\b[MNO][A-Za-z0-9_-]{23,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}"),
        ("a signed token", r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ]
] + [
    rule("secret", "look",
         r"(?i)\b(?:password|passwd|api_?key|secret|access_?token|client_?secret)\b[\"']?\s*[:=]\s*[\"'][^\"'\s{}$<>]{8,}[\"']",
         "looks like it has a password or key in it"),
]

BLOBS = [
    rule("blob", "error", r"[A-Za-z0-9+/_-]{240,}={0,2}|(?:\\x[0-9a-fA-F]{2}){24,}|(?:\\u[0-9a-fA-F]{4}){24,}|"
                          r"(?:0x[0-9a-fA-F]{1,2}\s*,\s*){32,}|\b[0-9a-fA-F]{200,}\b",
         "has a long block of data that nobody can read. Put pictures and sounds into files"),
    rule("blob", "look", r"[A-Za-z0-9+/]{120,}={0,2}|(?:\b\d{1,3}\s*,\s*){64,}",
         "has a block of data. Look at what it is"),
]

# First bytes of files that are never source code.
MAGIC = [
    (b"\x7fELF", "a program for Linux"),
    (b"MZ", "a program for Windows"),
    (b"\xfe\xed\xfa\xce", "a program for macOS"),
    (b"\xfe\xed\xfa\xcf", "a program for macOS"),
    (b"\xce\xfa\xed\xfe", "a program for macOS"),
    (b"\xcf\xfa\xed\xfe", "a program for macOS"),
    (b"\xca\xfe\xba\xbe", "a program for Java or macOS"),
    (b"\x00asm", "a WebAssembly program"),
    (b"PK\x03\x04", "a ZIP archive"),
    (b"PK\x05\x06", "a ZIP archive"),
    (b"\x1f\x8b", "a gzip archive"),
    (b"7z\xbc\xaf\x27\x1c", "a 7z archive"),
    (b"Rar!\x1a\x07", "a RAR archive"),
    (b"\xfd7zXZ\x00", "an xz archive"),
    (b"BZh", "a bzip2 archive"),
    (b"\x28\xb5\x2f\xfd", "a zstd archive"),
    (b"!<arch>", "an archive or a library"),
    (b"MSCF", "a CAB archive"),
    (b"\x4c\x00\x00\x00\x01\x14\x02\x00", "a Windows shortcut"),
    (b"\xd0\xcf\x11\xe0", "an old Office file or an installer"),
    (b"%PDF", "a PDF file"),
    (b"SQLite format 3", "a database"),
]
# Names that Windows or a file manager starts with a double click.
RUNNABLE = {".exe", ".dll", ".so", ".dylib", ".msi", ".com", ".scr", ".pif", ".lnk", ".url", ".reg", ".vbs",
            ".vbe", ".wsf", ".hta", ".jar", ".class", ".pyc", ".pyd", ".node", ".wasm", ".appimage",
            ".deb", ".rpm", ".apk", ".dmg", ".pkg", ".zip", ".gz", ".xz", ".7z", ".rar", ".tar", ".iso",
            ".usrdeckplugin", ".streamdeckplugin", ".sdplugin"}
SCRIPTS_TO_LOOK_AT = {".bat", ".cmd", ".ps1", ".sh", ".desktop"}

# Characters that make a text look different from what it is.
TURNS_TEXT = re.compile("[\u202a-\u202e\u2066-\u2069]")
INVISIBLE = re.compile(
    "[\u200b\u2060-\u2064\u00ad\u180e\u115f\u1160\u3164\uffa0]|(?<!^)\ufeff|"
    "[\U000e0000-\U000e007f\U000e0100-\U000e01ef]|[\ufe00-\ufe0f]{2,}|[\ufe00-\ufe0d]"
)
CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
MAYBE_HIDDEN = re.compile("[\u200c-\u200f\ue000-\uf8ff\U000f0000-\U0010ffff]")
LOOKS_LATIN = re.compile(r"[A-Za-z][\u0400-\u04ff]|[\u0400-\u04ff][A-Za-z]|[A-Za-z][ΑΒΕΖΗΙΚΜΝΟΡΤΥΧο]|[ΑΒΕΖΗΙΚΜΝΟΡΤΥΧο][A-Za-z]")

ADDRESS = re.compile(r"(?i)\b(?:https?|wss?|ftp|mqtts?|tcp)://([a-z0-9._*-]+(?::\d+)?)")
QUOTED_HOST = re.compile(
    r"(?i)[\"'`]((?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|de|eu|me|co|xyz|info|cloud|ai|gg|tv|ru|cn|top|site|online))"
    r"(?::\d+)?[\"'`/]")

# Names that belong to others. An entry can say what it works with, but not be called like it.
BRANDS = re.compile(
    r"(?i)\b(?:elgato|stream ?deck|corsair|wave ?link|opendeck|mandodeck|touch ?portal|loupedeck|"
    r"razer|logitech|spotify|tidal|discord|twitch|youtube|google|apple|microsoft|windows|xbox|"
    r"playstation|nintendo|steam|netflix|obs(?: studio)?|openxlr|goxlr|tiktok|instagram|facebook|"
    r"whatsapp|telegram|slack|zoom|teams|philips|hue|home ?assistant|github|adobe|photoshop|disney|"
    r"marvel|pok[eé]mon|minecraft)\b")
BIG_WORDS = re.compile(r"(?i)\b(?:official|offiziell|endorsed|certified|verified|approved|safe|virus.?free|partner)\b")

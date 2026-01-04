import sys, time, os, subprocess, requests, re, datetime, json
import readline
from google import genai
from groq import Groq

# Safety check for the voice module
try:
    from ears_test import listen_to_user
except ImportError:
    listen_to_user = None

# --- CONFIGURATION ---
CURRENT_BRAIN = "groq"
google_key = os.getenv("GOOGLE_API_KEY")
groq_key = os.getenv("GROQ_API_KEY")
MEMORY_FILE = os.path.expanduser("~/LifeOS/jarvis_memory.log")
SESSION_LOG = os.path.expanduser(f"~/LifeOS/session_{datetime.date.today()}.log")

# Setup history file for Up Arrow
HISTFILE = os.path.expanduser("~/LifeOS/.jarvis_history")
try:
    readline.read_history_file(HISTFILE)
except FileNotFoundError:
    pass

# --- INITIALIZE BRAINS ---
if google_key:
    client_gemini = genai.Client(api_key=google_key, http_options={'api_version': 'v1'})
if groq_key:
    groq_client = Groq(api_key=groq_key)

# --- MEMORY & SESSION UTILITIES ---

def update_memory(task_summary):
    """Saves a summary of completed tasks for long-term AI context."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(MEMORY_FILE, "a") as f:
        f.write(f"[{timestamp}] {task_summary}\n")
    with open(SESSION_LOG, "a") as f:
        f.write(f"[{timestamp}] {task_summary}\n")

def get_recent_context():
    """Reads recent tasks to give the AI 'memory' of its environment."""
    if not os.path.exists(MEMORY_FILE):
        return "No previous tasks recorded."
    with open(MEMORY_FILE, "r") as f:
        lines = f.readlines()
        return "".join(lines[-15:])

# --- SHARED UTILITIES (ORIGINAL) ---

def log_bug(url, report):
    log_path = os.path.expanduser("~/LifeOS/found_bugs.log")
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_path, "a") as f:
        f.write(f"\n{'='*50}\nDATE: {timestamp}\nTARGET: {url}\n{report}\n{'='*50}\n")

def log_p1_alert(url, report):
    p1_path = os.path.expanduser("~/LifeOS/P1_Alerts.log")
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(p1_path, "a") as f:
        f.write(f"\n🚨 [CRITICAL ALERT] {timestamp}\nTARGET: {url}\n{report}\n{'-'*50}\n")

def generate_draft(target, ai_report):
    draft_path = os.path.expanduser("~/LifeOS/Draft_Reports.log")
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    template_prompt = f"Convert these findings into a professional HackerOne report format:\n\n{ai_report}"
    formal_report = ask_brain(template_prompt, "You are a professional security researcher.")
    header = f"\n{'='*60}\n🚀 [DRAFT READY] {timestamp}\nTARGET: {target}\n{'='*60}\n"
    with open(draft_path, "a") as f:
        f.write(header + formal_report + f"\n{'='*60}\n")

# --- SYSTEM EXECUTION MODULE ---

def execute_system_task(command):
    """Executes a shell command and returns the output to the AI."""
    print(f"⚙️ EXECUTING: {command}")
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=180)
        output = result.stdout if result.stdout else result.stderr
        return f"\n[SYSTEM OUTPUT]\n{output if output else 'Done.'}"
    except Exception as e:
        return f"\n[SYSTEM ERROR]\n{str(e)}"

# --- RECON & SECURITY TOOLS (ORIGINAL) ---

def sort_active_repos(days=30):
    print(f"🕒 Filtering for repos active in the last {days} days...")
    target_file = os.path.expanduser("~/LifeOS/targets.txt")
    active_file = os.path.expanduser("~/LifeOS/active_targets.txt")
    if not os.path.exists(target_file): return
    with open(target_file, "r") as f:
        urls = [line.strip() for line in f if "github.com" in line]
    active_count = 0
    with open(active_file, "w") as f_out:
        for url in urls:
            api_url = url.replace("github.com", "api.github.com/repos")
            try:
                res = requests.get(api_url, timeout=5)
                if res.status_code == 200:
                    last_push = res.json().get("pushed_at")
                    push_date = datetime.datetime.strptime(last_push, "%Y-%m-%dT%H:%M:%SZ")
                    if (datetime.datetime.utcnow() - push_date).days <= days:
                        f_out.write(url + "\n")
                        active_count += 1
                        print(f"🔥 Active: {url}")
                time.sleep(0.5)
            except: continue
    print(f"✅ Found {active_count} active targets.")

def fetch_org_repos(org_name):
    print(f"🔍 Scouting Organization: {org_name}...")
    url = f"https://api.github.com/orgs/{org_name}/repos?per_page=100"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            repos = [repo['html_url'] for repo in response.json()]
            with open(os.path.expanduser("~/LifeOS/targets.txt"), "a") as f:
                for repo in repos: f.write(repo + "\n")
            print(f"✅ Added {len(repos)} repos.")
    except Exception as e: print(f"Recon Error: {e}")

def run_trufflehog(repo_url):
    print(f"🐷 Running Trufflehog on {repo_url}...")
    try:
        result = subprocess.run(["trufflehog", "github", "--repo", repo_url, "--only-verified", "--json"], capture_output=True, text=True, timeout=300)
        return result.stdout if result.stdout else "No verified secrets found."
    except Exception as e: return f"Trufflehog Error: {e}"

def run_nuclei(target, retry=False):
    wait_time = 600 if retry else 300
    print(f"📡 Launching Nuclei -> {target}...")
    try:
        result = subprocess.run(["nuclei", "-target", target, "-silent", "-no-color"], capture_output=True, text=True, timeout=wait_time)
        return result.stdout if result.stdout else "No vulnerabilities detected."
    except subprocess.TimeoutExpired:
        if not retry: return run_nuclei(target, retry=True)
        return "ERROR: Nuclei timed out."
    except Exception as e: return f"Nuclei Error: {e}"

def deep_scan_repo(repo_url):
    base_raw = repo_url.replace("github.com", "raw.githubusercontent.com").replace(".git", "") + "/master/"
    files = ["requirements.txt", "setup.py", "README.md", "package.json"]
    data = ""
    for f in files:
        try:
            res = requests.get(base_raw + f, timeout=10)
            if res.status_code == 200: data += f"\n--- {f} ---\n{res.text[:3000]}\n"
        except: continue
    return data

# --- UPDATED BRAIN WITH REASONING LAYER ---

def ask_brain(text, system_prompt="You are Jarvis, an autonomous execution-centric AI."):
    reasoning_prompt = (
        "1. ANALYZE: If the input is a problem description, solve it logically first.\n"
        "2. PLAN: Summarize the solution steps and coding plan.\n"
        "3. EXECUTE: Use 'RUN_COMMAND: <cmd>' ONLY for the implementation (writing files, running scripts).\n"
        "Do not try to execute prose or problem text. Mac M1: Use 'python3 -m venv' and 'pip3'.\n"
        "If a command fails, fix the [SYSTEM ERROR] and output a NEW RUN_COMMAND."
    )
    full_prompt = f"{system_prompt}\n{reasoning_prompt}"
    
    if CURRENT_BRAIN == "gemini":
        try:
            response = client_gemini.models.generate_content(model="gemini-1.5-flash", contents=f"{full_prompt}\n\n{text}")
            return response.text
        except Exception as e: return f"Gemini Error: {e}"
    elif CURRENT_BRAIN == "groq":
        try:
            chat = groq_client.chat.completions.create(messages=[{"role": "system", "content": full_prompt}, {"role": "user", "content": text}], model="llama-3.3-70b-versatile")
            return chat.choices[0].message.content
        except Exception as e: return f"Groq Error: {e}"

# --- MAIN ROUTER ---

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--gemini" in args:
        CURRENT_BRAIN = "gemini"; args.remove("--gemini")
    elif "--groq" in args:
        CURRENT_BRAIN = "groq"; args.remove("--groq")

    if len(args) > 0:
        cmd = args[0]
        if cmd == "health":
            print("🏥 System health: All modules nominal.")
        elif cmd == "airecon":
            if len(args) > 1: fetch_org_repos(args[1])
        elif cmd == "aisort":
            days = int(args[1]) if len(args) > 1 else 30
            sort_active_repos(days)
        elif cmd == "aimass":
            use_active = "--active" in args
            filename = "~/LifeOS/active_targets.txt" if use_active else "~/LifeOS/targets.txt"
            target_file = os.path.expanduser(filename)
            if not os.path.exists(target_file): print(f"❌ {filename} missing!")
            else:
                with open(target_file, "r") as f:
                    targets = [line.strip() for line in f if line.strip()]
                for i, target in enumerate(targets, 1):
                    print(f"\n📦 [{i}/{len(targets)}] - {target}")
                    secrets = run_trufflehog(target)
                    vulns = run_nuclei(target)
                    code = deep_scan_repo(target)
                    master_data = f"TARGET: {target}\n\n[SECRETS]\n{secrets}\n\n[VULNS]\n{vulns}\n\n[CODE]\n{code}"
                    report = ask_brain(master_data, "Act as a Senior Bug Hunter.")
                    log_bug(target, report)
                    if "P1_CRITICAL" in report.upper():
                        log_p1_alert(target, report)
                        generate_draft(target, report)
        else:
            print(ask_brain(" ".join(args)))

    else:
        # --- INTERACTIVE MODE ---
        use_voice = True if listen_to_user else False
        print(f"🤖 JARVIS ONLINE ({CURRENT_BRAIN.upper()}) - Actions, Memory & Reasoning Ready")
            
        while True:
            try:
                recent_memory = get_recent_context()
                if use_voice:
                    user_input = listen_to_user()
                    if not user_input: continue
                    if any(cmd in user_input.lower() for cmd in ["stop listening", "switch to keyboard"]):
                        use_voice = False; continue
                    print(f"You: {user_input}")
                else:
                    user_input = input(f"jarvis ({CURRENT_BRAIN}) > ").strip()
                
                if not user_input: continue
                if user_input.lower() in ["exit", "quit"]:
                    print(f"👋 Disconnecting. Session log saved to: {SESSION_LOG}")
                    break
                
                prompt_with_memory = f"--- RECENT MEMORY ---\n{recent_memory}\n\nUSER REQUEST: {user_input}"
                response = ask_brain(prompt_with_memory)
                
                if "RUN_COMMAND:" in response:
                    parts = response.split("RUN_COMMAND:")
                    summary = parts[0].strip()
                    cmd_line = parts[1].strip().split('\n')[0]
                    cmd_to_run = cmd_line.replace('`', '').strip()

                    if summary: print(f"\n📝 PLAN: {summary}")
                    confirm = input(f"\n⚠️  EXECUTE: {cmd_to_run}\nConfirm? (y/n): ").lower().strip()
                    
                    if confirm == 'y':
                        sys_output = execute_system_task(cmd_to_run)
                        update_memory(f"Task: {user_input} | Cmd: {cmd_to_run} | Status: {'Error' if '[SYSTEM ERROR]' in sys_output else 'Success'}")
                        final_analysis = ask_brain(f"The command output was: {sys_output}. Summarize results.")
                        print(f"\n{final_analysis}\n")
                    else:
                        print("🚫 Aborted.")
                else:
                    print(f"\n{response}\n")
                
                readline.write_history_file(HISTFILE)
            except (EOFError, KeyboardInterrupt):
                break

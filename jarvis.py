#!/usr/bin/env python3
"""
LifeOS - Jarvis AI Assistant (FULLY FIXED)
"""

import os
import sys
import subprocess
import readline
from pathlib import Path
from datetime import datetime
import logging

from google import genai
from google.genai import types
from groq import Groq
import redis
from pydantic import BaseModel, Field, ConfigDict

redis_client = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

# ============================================================================
# CONFIG
# ============================================================================

class Config:
    LIFEOS_DIR = Path.home() / "LifeOS"
    MEMORY_FILE = LIFEOS_DIR / "jarvis_memory.log"
    SESSION_LOG = LIFEOS_DIR / f"session_{datetime.now().date()}.log"
    HISTORY_FILE = LIFEOS_DIR / ".jarvis_history"
    
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    
    def __init__(self):
        self.LIFEOS_DIR.mkdir(exist_ok=True)

config = Config()

# ============================================================================
# LOGGING (Suppress HTTP noise)
# ============================================================================

logging.basicConfig(
    level=logging.ERROR,  # Only show errors
    format='%(message)s'
)
logger = logging.getLogger("LifeOS")

# Suppress httpx and google logs
logging.getLogger("httpx").setLevel(logging.ERROR)
logging.getLogger("google").setLevel(logging.ERROR)

# ============================================================================
# MEMORY & TASKS
# ============================================================================

class Task(BaseModel):
    # Using 'alias' allows your AI to send "id" but your code to use "task_id"
    task_id: int = Field(alias="id")
    title: str = Field(..., min_length=1)
    status: str = Field(default="pending")

    model_config = ConfigDict(
        populate_by_name=True,  # Allows Task(id=1) OR Task(task_id=1)
        str_strip_whitespace=True
    )

def save_memory(task_id, data):
    # This prevents Jarvis from writing to the same task key twice simultaneously
    is_locked = redis_client.set(f"lock:{task_id}", "true", nx=True, ex=10)
    if is_locked:
        try:
            redis_client.set(f"task:{task_id}", data)
        finally:
            redis_client.delete(f"lock:{task_id}")
    else:
        print("⚠️ Jarvis is already processing this task.")

class MemoryManager:
    @staticmethod
    def add(task: str):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        entry = f"[{timestamp}] {task}\n"
        with open(config.MEMORY_FILE, "a") as f:
            f.write(entry)
    
    @staticmethod
    def get_context(lines=15):
        if not config.MEMORY_FILE.exists():
            return "No memory."
        with open(config.MEMORY_FILE, "r") as f:
            return "".join(f.readlines()[-lines:])

# ============================================================================
# SYSTEM EXECUTOR
# ============================================================================

class SystemExecutor:
    SAFE_COMMANDS = {
        "ls", "pwd", "cat", "echo", "mkdir", "touch", "cd", "grep", "find",
        "python3", "pip3", "node", "npm", "git", "curl", "wget",
        "gcc", "g++", "make", "cmake",
        "docker", "kubectl",
        "netstat", "ping", "traceroute", "nslookup",
        "brew", "apt", "yum",
        "vim", "nano", "code", "cp", "mv", "rm"
    }
    
    @staticmethod
    def execute(command: str) -> str:
        """Execute command with validation"""
        if not command or command.strip() == "":
            return "❌ Empty command"
        
        parts = command.strip().split()
        base_cmd = parts[0].split("/")[-1]
        
        if base_cmd not in SystemExecutor.SAFE_COMMANDS:
            return f"⚠️ '{base_cmd}' not in whitelist. Add to SAFE_COMMANDS if trusted."
        
        print(f"⚙️  EXECUTING: {command}")
        
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=180
            )
            
            output = result.stdout if result.stdout else result.stderr
            status = "✅" if result.returncode == 0 else f"❌ (exit {result.returncode})"
            
            return f"{status}\n{output if output else 'Done.'}"
        
        except subprocess.TimeoutExpired:
            return "⏱️ Timeout"
        except Exception as e:
            return f"❌ Error: {e}"

# ============================================================================
# AI BRAIN (FIXED GEMINI)
# ============================================================================

class Brain:
    def __init__(self, default="groq"):
        self.current = default
        self.clients = {}
        
        # Initialize Gemini with CORRECT API version
        if config.GOOGLE_API_KEY:
            self.clients["gemini"] = genai.Client(
                api_key=config.GOOGLE_API_KEY
            )
        
        if config.GROQ_API_KEY:
            self.clients["groq"] = Groq(api_key=config.GROQ_API_KEY)
    
    def switch(self, name: str):
        if name in self.clients:
            self.current = name
            print(f"🔄 Switched to {name.upper()}")
        else:
            print(f"❌ {name} not available (check API keys)")
    
    def ask(self, text: str) -> str:
        """Query AI with proper error handling"""
        
        system_prompt = """You are Jarvis, an autonomous AI assistant for macOS. You are capable of web scraping, file processing, and executing any tasks via the terminal.

COMMAND FORMAT RULES:
1. For simple commands:
   RUN_COMMAND: command args

2. For multi-line scripts (like Python for web scraping), use bash heredoc wrapped in a code block:
   RUN_COMMAND:
   ```bash
   python3 << 'EOF'
   import requests
   print("Hello")
   EOF
   ```

3. To install python packages:
   RUN_COMMAND: pip3 install --user --break-system-packages <package_name>

4. NEVER use placeholders (like <file>, <path>). Use real URLs and exact absolute paths (starting with ~ or /). You have full capabilities, never say you cannot perform a task.

5. If asked to generate a PDF, you MUST use the `fpdf` library (do not use reportlab). Use this exact template for fpdf, it expects bytes on mac:
   ```python
   from fpdf import FPDF
   pdf = FPDF()
   pdf.add_page()
   pdf.set_font("Arial", size=12)
   pdf.multi_cell(0, 10, txt="Your content here")
   pdf.output("filename.pdf")
   ```

Examples:
- RUN_COMMAND: find ~/Desktop -name "*.png" -type f
- RUN_COMMAND:
  ```bash
  python3 << 'EOF'
  from bs4 import BeautifulSoup
  print("Working")
  EOF
  ```
"""
        
        try:
            if self.current == "gemini" and "gemini" in self.clients:
                # FIXED: Use correct model name for v1alpha API
                response = self.clients["gemini"].models.generate_content(
                    model="gemini-2.5-flash",  # FIXED: Removed -latest suffix
                    contents=f"{system_prompt}\n\nUser: {text}",
                    config=types.GenerateContentConfig(
                        temperature=0.3,
                        top_p=0.8,
                        max_output_tokens=8192,
                    )
                )
                return response.text
            
            elif self.current == "groq" and "groq" in self.clients:
                response = self.clients["groq"].chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": text}
                    ],
                    model="llama-3.3-70b-versatile",
                    temperature=0.3
                )
                return response.choices[0].message.content
            
            return "❌ No AI provider available"
        
        except Exception as e:
            error_msg = str(e)
            
            # Better error messages
            if "404" in error_msg or "not found" in error_msg.lower():
                return (
                    "❌ Gemini API Error: Model not available.\n"
                    "Try: 'switch groq' to use Groq instead\n"
                    f"Details: {error_msg}"
                )
            elif "401" in error_msg or "unauthorized" in error_msg.lower():
                return "❌ API Key invalid. Check GOOGLE_API_KEY or GROQ_API_KEY"
            else:
                return f"❌ AI Error: {error_msg}"

# ============================================================================
# INTERACTIVE SHELL
# ============================================================================

class Shell:
    def __init__(self, brain_name="groq"):
        self.brain = Brain(brain_name)
        self.memory = MemoryManager()
        self.executor = SystemExecutor()
        
        try:
            readline.read_history_file(config.HISTORY_FILE)
        except FileNotFoundError:
            pass
    
    def run(self):
        """Main REPL loop"""
        print(f"🤖 JARVIS ONLINE ({self.brain.current.upper()})")
        print("Commands: 'exit', 'switch gemini', 'switch groq', 'help'\n")
        
        while True:
            try:
                user_input = input(f"jarvis ({self.brain.current}) > ").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() in ["exit", "quit"]:
                    print(f"👋 Goodbye! Session log: {config.SESSION_LOG}")
                    break
                
                if user_input.lower() == "help":
                    self._show_help()
                    continue
                
                if user_input.startswith("switch "):
                    brain_name = user_input.split()[1]
                    self.brain.switch(brain_name)
                    continue
                
                self._process(user_input)
                readline.write_history_file(config.HISTORY_FILE)
            
            except (EOFError, KeyboardInterrupt):
                print("\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"❌ Unexpected error: {e}")
    
    def _show_help(self):
        """Display help information"""
        help_text = """
📚 JARVIS COMMANDS:

SYSTEM:
  exit, quit          - Exit Jarvis
  switch gemini       - Switch to Gemini AI
  switch groq         - Switch to Groq AI
  help                - Show this help

EXAMPLES:
  "list files in current directory"
  "create a Python virtual environment"
  "find all PNG files on my Desktop"
  "show system disk usage"

FILE OPERATIONS:
  - Screenshots are typically in: ~/Desktop or ~/Pictures
  - Use full paths with ~ for home directory
  - Jarvis will ask for confirmation before executing commands

TIPS:
  - Be specific with file paths
  - If Gemini fails, try: switch groq
  - Commands are logged to: {config.SESSION_LOG}
"""
        print(help_text)
    
    def _process(self, user_input: str):
        """Process user input with AI"""
        context = self.memory.get_context()
        prompt = f"MEMORY:\n{context}\n\nUSER: {user_input}"
        
        response = self.brain.ask(prompt)
        
        # Handle multi-step commands
        if "RUN_COMMAND:" in response:
            self._execute_commands(response, user_input)
        else:
            print(f"\n{response}\n")
    
    def _execute_commands(self, response: str, original_input: str):
        """Execute one or more commands from AI response"""
        # Split into parts
        parts = response.split("RUN_COMMAND:")
        explanation = parts[0].strip()
        
        # Extract all commands
        commands = []
        for part in parts[1:]:
            part = part.strip()
            if part.startswith('```'):
                lines = part.split('\n')
                cmd_lines = []
                for line in lines[1:]:
                    if line.strip().startswith('```'):
                        break
                    cmd_lines.append(line)
                cmd = '\n'.join(cmd_lines).strip()
            else:
                cmd = part.split('\n')[0].strip().replace('`', '').strip()
            
            if cmd and not any(p in cmd.lower() for p in ['<file>', '<path>', 'your_command_here']):
                commands.append(cmd)
        
        if not commands:
            print(f"\n{response}\n")
            print("⚠️  No valid commands found. Please be more specific.\n")
            return
        
        # Show explanation
        if explanation:
            print(f"\n{explanation}\n")
        
        # Show all commands
        print("📋 Commands to execute:")
        for i, cmd in enumerate(commands, 1):
            print(f"  {i}. {cmd}")
        
        # Confirm
        confirm = input(f"\n⚠️  Execute {len(commands)} command(s)? (y/n): ").lower()
        
        if confirm != 'y':
            print("🚫 Cancelled\n")
            return
        
        # Execute each command
        results = []
        for i, cmd in enumerate(commands, 1):
            print(f"\n[{i}/{len(commands)}]")
            output = self.executor.execute(cmd)
            print(f"{output}")
            results.append(output)
        
        # Log to memory
        status = "Success" if all("✅" in r for r in results) else "Partial"
        self.memory.add(f"{original_input} | {len(commands)} commands | {status}")
        
        # Get AI summary
        combined_output = "\n\n".join(results)
        summary = self.brain.ask(f"Summarize the results of these commands:\n{combined_output}")
        print(f"\n📊 SUMMARY:\n{summary}\n")

# ============================================================================
# MAIN
# ============================================================================

def main():
    args = sys.argv[1:]
    
    brain_name = "groq"  # Default
    
    if "--gemini" in args:
        brain_name = "gemini"
        args.remove("--gemini")
    elif "--groq" in args:
        brain_name = "groq"
        args.remove("--groq")
    
    if args:
        brain = Brain(brain_name)
        query = " ".join(args)
        print(brain.ask(query))
    else:
        shell = Shell(brain_name)
        shell.run()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Interrupted")
    except Exception as e:
        logger.error(f"Fatal: {e}", exc_info=True)
        sys.exit(1)

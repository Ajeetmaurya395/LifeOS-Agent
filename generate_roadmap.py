from fpdf import FPDF

class PDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 16)
        self.cell(0, 10, 'LifeOS Project: Zero to Hired Roadmap', 0, 1, 'C')
        self.ln(10)

    def chapter_title(self, num, label):
        self.set_font('Arial', 'B', 12)
        self.set_fill_color(200, 220, 255)
        self.cell(0, 6, f'Phase {num}: {label}', 0, 1, 'L', 1)
        self.ln(4)

    def chapter_body(self, body):
        self.set_font('Arial', '', 11)
        self.multi_cell(0, 10, body)
        self.ln()

pdf = PDF()
pdf.add_page()

# --- Phase 1 ---
pdf.chapter_title(1, 'The System Foundation (Current Focus)')
body_1 = (
    "Goal: Build a robust 'System Admin' agent that controls macOS safely.\n"
    "Tasks:\n"
    "1. [ ] File Organization: Create a tool to sort Downloads by file type (images, docs, installers).\n"
    "2. [ ] Space Cleaner: Use 'shutil' and 'os' to find files >500MB and ask to delete.\n"
    "3. [ ] Safety Layer: Implement a 'dry_run' mode (Agent lists files but waits for 'Y' to delete).\n"
    "4. [ ] Voice Integration: Ensure 'Jarvis' can hear a command and execute a cleanup script.\n"
    "Deliverable: A GitHub repo 'LifeOS-Core' with a working system_admin.py module."
)
pdf.chapter_body(body_1)

# --- Phase 2 ---
pdf.chapter_title(2, 'Skill Expansion (The "Wow" Factor)')
body_2 = (
    "Goal: Add specialized vertical skills to show versatility.\n"
    "Tasks:\n"
    "1. [ ] Finance Module: Integrate 'yfinance' for RSI/MACD analysis (Paper Trading).\n"
    "2. [ ] Music Module: Integrate 'audiocraft' or 'mido' for local audio generation.\n"
    "3. [ ] Research Module: Build the 'Deep Research' scraper for complex topics.\n"
    "Deliverable: Update repo with /modules folder containing market_analyst.py and music_composer.py."
)
pdf.chapter_body(body_2)

# --- Phase 3 ---
pdf.chapter_title(3, 'Enterprise Architecture (The "Hired" Phase)')
body_3 = (
    "Goal: Move from 'Script' to 'System'. Startups hire for Architecture, not just scripts.\n"
    "Tasks:\n"
    "1. [ ] Structured Outputs: Force Gemini to output JSON, not text.\n"
    "2. [ ] Memory (RAG): Connect a Vector DB (Chroma/Pinecone) so Jarvis remembers past tasks.\n"
    "3. [ ] Function Calling: Implement strict tool routing (don't let the LLM guess).\n"
    "Deliverable: A diagram in README showing the 'Brain -> Router -> Tool' architecture."
)
pdf.chapter_body(body_3)

# --- Phase 4 ---
pdf.chapter_title(4, 'Deployment & Visibility (The "Offer" Phase)')
body_4 = (
    "Goal: Make the project visible to CTOs and Recruiters.\n"
    "Tasks:\n"
    "1. [ ] Demo Video: Record a 60s screen capture of voice-controlling the system.\n"
    "2. [ ] LinkedIn/X Post: Share the video with 'Agentic AI' and 'Open Interpreter' tags.\n"
    "3. [ ] Resume Update: Rename 'Projects' to 'Engineering Experience' and list LifeOS.\n"
    "Deliverable: 3 Interviews scheduled via cold DMs."
)
pdf.chapter_body(body_4)

pdf.output('LifeOS_Roadmap.pdf', 'F')
print("✅ PDF Generated: LifeOS_Roadmap.pdf")

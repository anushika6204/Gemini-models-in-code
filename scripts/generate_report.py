"""Build docs/project_report.pdf from the source, reflection and evidence files."""
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (Image, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

from metrics import summarise

ROOT = Path(__file__).resolve().parent.parent
S = getSampleStyleSheet()
CODE = S["Code"]
CODE.fontSize, CODE.leading, CODE.leftIndent = 7, 8.6, 0
CELL = S["BodyText"].clone("cell", fontSize=8, leading=10)
story: list = []


def h(text, level=1):
    story.append(Paragraph(escape(text), S[f"Heading{level}"]))


def p(text):
    story.append(Paragraph(escape(text), S["BodyText"]))


def code(text):
    lines = []
    for line in text.splitlines():
        lines += textwrap.wrap(line, 108, subsequent_indent="    ",
                               replace_whitespace=False, drop_whitespace=False) or [""]
    story.append(Preformatted("\n".join(lines), CODE))
    story.append(Spacer(1, 8))


def table(rows, widths):
    data = [[Paragraph(escape(str(c)), CELL) for c in row] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe7f5")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.extend([t, Spacer(1, 10)])


def evidence(name):
    for mode, label in (("live", "Live run"), ("offline", "Offline, simulated model responses")):
        path = ROOT / "evidence" / mode / f"{name}.txt"
        if path.exists():
            h(f"Evidence: {label}", 3)
            code(path.read_text(encoding="utf-8"))


def footer(canvas, doc):
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(A4[0] - 42, 24, f"Page {doc.page}")


live = (ROOT / "evidence" / "live").exists()
h("Implement Gemini Models in Code")
p("Project report: Google GenAI SDK, function declarations, response schema, multimodal input and safety settings.")
h("Evidence status", 2)
p("Live output is included below. Check each exit code before relying on it." if live else
  "No live Gemini run has been made yet. All model responses shown here are hand-written stand-ins. "
  "The tests and guardrail code really ran, but Gemini behaviour, latency, tokens and cost are not proven. "
  "Set GEMINI_API_KEY and run: python scripts/capture_evidence.py")

h("1. Objectives and coverage", 2)
table([["Task", "Module", "Success test", "Failure test"],
       ["1 SDK setup", "step01, step04", "Text returned", "Missing API key"],
       ["2 Function declarations", "step05", "Two tools executed", "Bad call, hop limit"],
       ["3 Response schema", "step06", "Ticket validated", "Invalid object quarantined"],
       ["4 Multimodal", "step07", "Receipt fields extracted", "Not an image, wrong total"],
       ["5 Safety settings", "step08", "Normal reply", "Prompt and response blocks"],
       ["Stretch (stand-in loop)", "step09", "Model decision picks route", "Not covered"]],
      [120, 90, 150, 150])

h("2. Architecture", 2)
p("A command line entry point calls a task module. Every model request passes through GuardedModel, "
  "which applies the token budget, deadline, retry policy and tracing. The client behind it is either "
  "the google-genai client or a scripted stand-in.")
code("""main.py -> task modules (step04-09)
                |
                v
        GuardedModel (step03) ----> Tracer (step02) ----> traces/*.json
          |             |
     google-genai    ScriptedClient (step10, tests and --offline)
          |
      Gemini API                 rejected output ----> quarantine/""")
p("Configuration comes from environment variables. The model defaults to gemini-2.5-flash, as in the "
  "starter code, and can be changed with GEMINI_MODEL.")

h("3. Guardrails", 2)
table([["Control", "Implementation", "Evidence"],
       ["Step limit", "max_hops = 5 in the tool loop", "guardrails: step_limit"],
       ["Timeout", "HTTP timeout and 30 s hard deadline", "guardrails: timeout"],
       ["Retry", "3 attempts, delays double, transient errors only", "guardrails: retry"],
       ["Token budget", "Reject when used + estimate + max output exceeds 20,000", "guardrails: budget"],
       ["Validation", "Finish reason, strict Pydantic, quarantine", "guardrails: validation"],
       ["Secret hygiene", "Environment only, trace redaction", "secrets scan"]], [90, 260, 160])
evidence("guardrails")
evidence("secrets")

h("4. Tasks", 2)
notes = {
    "task1": ("Task 1: SDK setup", "The client reads the key from the environment, sets an HTTP timeout and disables SDK retry so retries are counted once. The reply is returned only if it finished normally and is not empty."),
    "task2": ("Task 2: Function declarations", "Two tools are declared from Pydantic argument models. Calls are validated, executed and returned with their call id. The loop stops after max_hops."),
    "task3": ("Task 3: Response schema", "The Ticket schema is sent with a JSON MIME type, then the reply is validated in strict mode with extra fields forbidden."),
    "task4": ("Task 4: Multimodal", "The image is checked for existence, size and file signature before it is sent with the text prompt. Receipt fields are validated and item amounts must add up to the total. The sample image is synthetic."),
    "task5": ("Task 5: Safety settings", "Four harm categories use BLOCK_LOW_AND_ABOVE. Both prompt blocks and response blocks give a fixed fallback message. A live model may answer or refuse in plain text without a block, which is reported as blocked = false."),
    "agent": ("Stretch: agent loop", "The Topic 1 loop was not supplied, so a minimal stand-in asks Gemini for a plan and follows it. Replace it with the real Topic 1 loop to claim the bonus."),
}
for name, (title, text) in notes.items():
    h(title, 3)
    p(text)
    if name == "task4":
        story.append(Image(str(ROOT / "assets" / "sample_receipt.png"), width=195, height=157))
    evidence(name)

h("5. Testing", 2)
p("Tests use a scripted client, so they need no key and no network. They do not test the Gemini service.")
evidence("pytest")

h("6. Measurements", 2)
p("Counts and timings come from the JSON traces. Offline latency measures only local code and offline "
  "token figures are local estimates. Cost appears for live runs when PRICE_IN_PER_M and PRICE_OUT_PER_M "
  "are set from the current price list. Thinking tokens may be billed as output and are not included in the cost column.")
table(summarise(ROOT / "traces"), [86, 110, 40, 40, 48, 50, 52, 58])

h("7. Limitations and remaining work", 2)
for item in ["Capture live evidence for every task and check that the safety demo really blocks.",
             "The token budget relies on an estimate and can overshoot.",
             "A timed-out thread may keep running in the background.",
             "Extraction was designed around one clean sample image; accuracy is not measured.",
             "Commit history must be created by the author."]:
    p(f"- {item}")
h("8. Reflection", 2)
for para in (ROOT / "docs" / "reflection.md").read_text(encoding="utf-8").split("\n\n"):
    p(para)

story.append(PageBreak())
h("Appendix: source code", 2)
for path in sorted((ROOT / "src").glob("*.py")):
    h(f"src/{path.name}", 3)
    code(path.read_text(encoding="utf-8"))

SimpleDocTemplate(str(ROOT / "docs" / "project_report.pdf"), pagesize=A4, leftMargin=42,
                  rightMargin=42, title="Gemini Models project report").build(
    story, onFirstPage=footer, onLaterPages=footer)
print("wrote docs/project_report.pdf")

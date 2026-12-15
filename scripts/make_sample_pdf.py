"""Generate the fictional sample filing used by the web UI's "Try a sample" button.

Run from the project root:  python scripts/make_sample_pdf.py
Every company and number in the PDF is invented.
"""
from fpdf import FPDF

SECTIONS = [
    ("Meridian Freight Co. - Fiscal 2026 Annual Report (SAMPLE, FICTIONAL)",
     "This document is a made-up sample for demonstrating FinDocQA. The company, people and "
     "every figure in it are invented."),
    ("Financial highlights",
     "Total revenue for fiscal 2026 was $812.4 million, up 9.6% from $741.2 million in fiscal 2025. "
     "Net income was $74.8 million, compared with $61.3 million in the prior year. "
     "Diluted earnings per share were $2.31. Operating margin improved to 13.2% from 12.1%. "
     "The board declared a dividend of $0.40 per share, payable quarterly."),
    ("Segment results",
     "The Ocean Freight segment generated $468.0 million of revenue, up 7.4%. "
     "The Road and Rail segment generated $251.7 million, up 12.8%, driven by new contracts in "
     "the Midwest. The Warehousing segment generated $92.7 million, up 11.3%."),
    ("Balance sheet and cash flow",
     "Cash and cash equivalents were $138.5 million at year end. Total debt was $402.0 million, "
     "and the net debt to EBITDA ratio was 1.9 times. Cash flow from operations was $118.2 million. "
     "Capital expenditures were $64.9 million, mostly for new container handling equipment."),
    ("Risk factors",
     "Fuel prices are our largest variable cost; a 10% rise in fuel costs would reduce annual "
     "operating income by about $21 million before hedging. Two customers accounted for 23% of "
     "revenue, so the loss of either would be material. Interest rate increases would raise the "
     "cost of our floating-rate debt, which makes up 35% of total borrowings."),
    ("Outlook",
     "For fiscal 2027 management expects revenue growth of 6% to 8% and capital expenditures of "
     "about $70 million. The company plans to open two new warehouses and retire eight older vessels."),
]

pdf = FPDF()
pdf.set_auto_page_break(auto=True, margin=18)
pdf.add_page()
for i, (heading, body) in enumerate(SECTIONS):
    pdf.set_font("Helvetica", "B", 15 if i == 0 else 12)
    pdf.multi_cell(0, 8, heading, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=11)
    pdf.multi_cell(0, 6, body, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
pdf.output("app/web/sample/meridian-freight-fy2026-sample.pdf")
print("written")

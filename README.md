# AI Resume Critic

An AI-powered resume critique web application built with **Streamlit** that analyzes resumes and provides structured feedback on impact, clarity, structure, and ATS friendliness.

The app parses PDF and DOCX resumes, extracts key sections, evaluates bullet points, and generates actionable recommendations to improve resume quality for technical roles.

---

## Features

- 📄 Upload resumes in **PDF** or **DOCX** format  
- 📊 Automated scoring across multiple dimensions:
  - Overall Score
  - Impact
  - Clarity
  - Structure
  - ATS Friendliness
- 🚩 Detects common resume red flags
- ✅ Generates quick, actionable improvement suggestions
- 🧠 Identifies resume sections (Experience, Education, Skills, etc.)
- 🔍 Displays extracted raw text for transparency and debugging

---

## Tech Stack

- **Python**
- **Streamlit** – frontend and app framework
- **PyMuPDF** – PDF text extraction
- **python-docx** – DOCX parsing
- **textstat** – readability analysis
- **Regex & rule-based NLP heuristics**

---

## How It Works

1. User uploads a resume (PDF/DOCX)
2. Resume text is extracted and cleaned
3. Bullet points and sections are identified
4. Resume is scored using heuristic-based analysis:
   - Action verbs
   - Quantifiable metrics
   - Readability
   - Structure and formatting
5. Feedback and recommendations are displayed in an interactive UI

---

## Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/mik44698/resume_critic.git
cd resume_critic
pip install -r requirements.txt
python -m streamlit run app.py
http://localhost:8501

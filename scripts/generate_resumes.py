"""Generate realistic sample resume files (PDF, DOCX, TXT) for testing and demos."""

from __future__ import annotations

from pathlib import Path

RESUMES: list[dict[str, object]] = [
    {
        "filename": "resume_john_doe.pdf",
        "format": "pdf",
        "lines": [
            "JOHN DOE",
            "Senior Python & Backend Software Engineer",
            "Email: john.doe@example.com | Phone: (555) 234-5678 | Location: Austin, TX",
            "LinkedIn: linkedin.com/in/johndoe | GitHub: github.com/johndoe",
            "",
            "PROFESSIONAL SUMMARY",
            "Results-driven Senior Software Engineer with 7+ years of experience designing",
            "scalable backend services, RESTful APIs, and distributed data pipelines using",
            "Python, FastAPI, Django, and PostgreSQL.",
            "",
            "TECHNICAL SKILLS",
            "- Languages: Python, SQL, Bash, Go",
            "- Frameworks: FastAPI, Django, Flask, Celery, Pytest",
            "- Cloud & DevOps: AWS (EC2, S3, Lambda, RDS), Docker, Kubernetes, GitHub Actions",
            "- Databases: PostgreSQL, Redis, MongoDB",
            "",
            "WORK EXPERIENCE",
            "Senior Backend Engineer | CloudPulse Inc. | 2022 - Present",
            "- Architected high-throughput Python microservices handling 12,000+ requests/min.",
            "- Built LLM tool-calling automation workflows reducing manual ticket triage by 45%.",
            "- Led migration from monolithic Flask app to containerized FastAPI services on AWS EKS.",
            "",
            "Software Engineer | FinTrack Solutions | 2019 - 2022",
            "- Developed automated ETL pipelines in Python processing 50M+ daily financial events.",
            "- Improved PostgreSQL query latency by 60% through indexing and connection pooling.",
            "",
            "EDUCATION",
            "B.S. in Computer Science, University of Texas at Austin (2018)",
        ],
    },
    {
        "filename": "resume_jane_smith.pdf",
        "format": "pdf",
        "lines": [
            "JANE SMITH",
            "Lead Data Scientist & Machine Learning Engineer",
            "Email: jane.smith@example.com | Phone: (555) 345-6789 | Location: Seattle, WA",
            "",
            "PROFESSIONAL SUMMARY",
            "Machine Learning Engineer with 6 years of Python experience building NLP,",
            "recommendation systems, and predictive analytics pipelines in production.",
            "",
            "TECHNICAL SKILLS",
            "- Languages: Python, R, SQL",
            "- ML & AI: PyTorch, Scikit-learn, Hugging Face Transformers, LangChain, FAISS",
            "- Data Engineering: Pandas, PySpark, Apache Airflow, Snowflake",
            "",
            "WORK EXPERIENCE",
            "Lead Data Scientist | InsightAI Labs | 2023 - Present",
            "- Fine-tuned transformer models in Python for enterprise document extraction.",
            "- Deployed RAG pipelines using FAISS and OpenAI/Anthropic function calling APIs.",
            "",
            "Data Scientist | NorthStar Retail | 2020 - 2023",
            "- Built customer churn prediction models in Python achieving 0.91 ROC-AUC.",
            "- Automated weekly feature engineering jobs with Airflow and Snowflake.",
            "",
            "EDUCATION",
            "M.S. in Data Science, University of Washington (2020)",
        ],
    },
    {
        "filename": "resume_sara_alvarez.pdf",
        "format": "pdf",
        "lines": [
            "SARA ALVAREZ",
            "Senior Technical Product Manager",
            "Email: sara.alvarez@example.com | Phone: (555) 456-7890 | Location: Chicago, IL",
            "",
            "PROFESSIONAL SUMMARY",
            "Product leader with 8 years of experience driving B2B SaaS platform growth,",
            "cross-functional agile delivery, user research, and go-to-market strategy.",
            "",
            "CORE COMPETENCIES",
            "- Product Strategy, Roadmapping, OKRs, Stakeholder Alignment",
            "- Agile / Scrum, Jira, Confluence, Figma, Amplitude, SQL Analytics",
            "- Enterprise Customer Discovery, Pricing & Packaging",
            "",
            "WORK EXPERIENCE",
            "Senior Product Manager | BrightWork SaaS | 2021 - Present",
            "- Launched workflow automation suite adopted by 400+ enterprise accounts.",
            "- Partnered with engineering and design teams to raise net retention from 108% to 124%.",
            "",
            "Product Manager | CivicCloud | 2018 - 2021",
            "- Owned onboarding funnel redesign, improving 30-day activation rate by 28%.",
            "",
            "EDUCATION",
            "MBA, Northwestern University Kellogg School of Management (2018)",
        ],
    },
    {
        "filename": "resume_alex_rivera.docx",
        "format": "docx",
        "lines": [
            "ALEX RIVERA",
            "Full-Stack Software Engineer",
            "Email: alex.rivera@example.com | Phone: (555) 567-8901 | Location: Denver, CO",
            "",
            "PROFESSIONAL SUMMARY",
            "Full-stack developer with 5 years of experience crafting modern web applications",
            "with TypeScript, React, Node.js, and Python FastAPI backends.",
            "",
            "TECHNICAL SKILLS",
            "- Frontend: TypeScript, React, Next.js, Tailwind CSS",
            "- Backend: Python (FastAPI), Node.js (Express), GraphQL, REST",
            "- Infrastructure: Docker, PostgreSQL, AWS S3, Vercel",
            "",
            "WORK EXPERIENCE",
            "Full-Stack Engineer | Summit Digital | 2022 - Present",
            "- Built customer analytics dashboard in React and Python FastAPI.",
            "- Implemented real-time WebSocket notifications and role-based access control.",
            "",
            "Software Developer | MileHigh Apps | 2020 - 2022",
            "- Maintained e-commerce storefront APIs in Node.js and PostgreSQL.",
            "",
            "EDUCATION",
            "B.S. in Software Engineering, Colorado State University (2020)",
        ],
    },
    {
        "filename": "resume_priya_patel.docx",
        "format": "docx",
        "lines": [
            "PRIYA PATEL",
            "Cloud & DevOps Infrastructure Engineer",
            "Email: priya.patel@example.com | Phone: (555) 678-9012 | Location: San Jose, CA",
            "",
            "PROFESSIONAL SUMMARY",
            "AWS-certified DevOps Engineer specializing in Infrastructure as Code, Kubernetes",
            "orchestration, observability, and Python-based cloud automation tooling.",
            "",
            "TECHNICAL SKILLS",
            "- Cloud & IaC: AWS, GCP, Terraform, CloudFormation, Ansible",
            "- Containers & CI/CD: Kubernetes, Docker, Helm, GitHub Actions, ArgoCD",
            "- Scripting & Automation: Python, Bash, Go",
            "",
            "WORK EXPERIENCE",
            "Senior DevOps Engineer | ScaleGrid Systems | 2021 - Present",
            "- Authored Python CLI tools to audit IAM permissions and automate cost tagging.",
            "- Managed multi-region EKS clusters supporting 99.99% SLA production workloads.",
            "",
            "Site Reliability Engineer | BayNet Cloud | 2019 - 2021",
            "- Reduced incident mean time to recovery (MTTR) by 50% using Prometheus & Grafana.",
            "",
            "EDUCATION",
            "B.S. in Computer Engineering, San Jose State University (2019)",
        ],
    },
    {
        "filename": "resume_michael_chen.txt",
        "format": "txt",
        "lines": [
            "MICHAEL CHEN",
            "Senior Frontend & UI/UX Engineer",
            "Email: michael.chen@example.com | Phone: (555) 789-0123 | Location: New York, NY",
            "",
            "PROFESSIONAL SUMMARY",
            "Creative Frontend Engineer with 6 years of experience building accessible,",
            "high-performance web interfaces and design systems with React and TypeScript.",
            "",
            "TECHNICAL SKILLS",
            "- Languages: TypeScript, JavaScript (ES2024), HTML5, CSS3/SASS",
            "- Frameworks & Tools: React, Next.js, Redux, Storybook, Playwright, Vite",
            "- Design & Accessibility: WCAG 2.2 AA, Figma, Responsive Design",
            "",
            "WORK EXPERIENCE",
            "Senior Frontend Engineer | PixelCraft Media | 2022 - Present",
            "- Architected a shared component library of 45+ accessible UI primitives.",
            "- Cut Largest Contentful Paint (LCP) by 38% via code splitting and asset optimization.",
            "",
            "Frontend Developer | MetroCommerce | 2019 - 2022",
            "- Implemented interactive checkout flows in React and Next.js.",
            "",
            "EDUCATION",
            "B.F.A. in Interactive Media, New York University (2019)",
        ],
    },
    {
        "filename": "resume_david_kim.txt",
        "format": "txt",
        "lines": [
            "DAVID KIM",
            "QA & Test Automation Engineer",
            "Email: david.kim@example.com | Phone: (555) 890-1234 | Location: Boston, MA",
            "",
            "PROFESSIONAL SUMMARY",
            "Quality Assurance Engineer with 4+ years of Python test automation experience,",
            "API contract validation, load testing, and CI/CD quality gate integration.",
            "",
            "TECHNICAL SKILLS",
            "- Languages: Python, JavaScript, SQL",
            "- Testing Frameworks: Pytest, Selenium, Playwright, Locust, Postman",
            "- CI/CD & Tools: Jenkins, GitHub Actions, Docker, Jira",
            "",
            "WORK EXPERIENCE",
            "QA Automation Engineer | HealthBridge Tech | 2022 - Present",
            "- Built an end-to-end Python and Pytest test suite covering 320+ API endpoints.",
            "- Integrated automated regression checks into GitHub Actions pull request pipelines.",
            "",
            "Junior QA Analyst | HarborSoft | 2020 - 2022",
            "- Created SQL data validation scripts and cross-browser Selenium test suites.",
            "",
            "EDUCATION",
            "B.S. in Information Systems, Northeastern University (2020)",
        ],
    },
]


def _write_txt(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_pdf(path: Path, lines: list[str]) -> None:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    for idx, line in enumerate(lines):
        pdf.set_x(pdf.l_margin)
        if idx == 0:
            pdf.set_font("Helvetica", style="B", size=16)
            pdf.cell(pdf.epw, 9, text=line, new_x="LMARGIN", new_y="NEXT")
        elif idx == 1:
            pdf.set_font("Helvetica", style="B", size=11)
            pdf.cell(pdf.epw, 7, text=line, new_x="LMARGIN", new_y="NEXT")
        elif line.isupper() and len(line) > 2:
            pdf.ln(2)
            pdf.set_font("Helvetica", style="B", size=11)
            pdf.cell(pdf.epw, 7, text=line, new_x="LMARGIN", new_y="NEXT")
        elif line == "":
            pdf.ln(3)
        else:
            pdf.set_font("Helvetica", size=10)
            pdf.multi_cell(pdf.epw, 5.5, text=line)

    pdf.output(str(path))


def _write_docx(path: Path, lines: list[str]) -> None:
    from docx import Document

    doc = Document()
    for idx, line in enumerate(lines):
        if idx == 0:
            doc.add_heading(line, level=1)
        elif line.isupper() and len(line) > 2:
            doc.add_heading(line, level=2)
        elif line == "":
            continue
        else:
            doc.add_paragraph(line)

    doc.save(str(path))


def generate_all(output_dir: Path | None = None) -> list[Path]:
    """Generate all sample resumes into output_dir (defaults to ../resumes)."""
    target_dir = output_dir or (Path(__file__).resolve().parent.parent / "resumes")
    target_dir.mkdir(parents=True, exist_ok=True)

    writers = {
        "txt": _write_txt,
        "pdf": _write_pdf,
        "docx": _write_docx,
    }

    created: list[Path] = []
    for item in RESUMES:
        filename = str(item["filename"])
        fmt = str(item["format"])
        lines = list(item["lines"])  # type: ignore[arg-type]
        out_path = target_dir / filename
        writers[fmt](out_path, lines)
        created.append(out_path)

    return created


if __name__ == "__main__":
    paths = generate_all()
    print(f"Generated {len(paths)} sample resumes:")
    for p in paths:
        print(f"  - {p}")

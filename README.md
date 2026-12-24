 <div align="center">

# 📄 ResumeIQ

### AI-Powered Resume Analyzer & ATS Optimization Platform

**Understand your resume. Identify skill gaps. Improve your job application strategy.**

An AI-powered resume analysis platform that evaluates resumes against job descriptions, identifies matching and missing skills, assesses qualifications, and provides actionable insights to help candidates optimize their resumes for Applicant Tracking Systems (ATS).

[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NLP](https://img.shields.io/badge/NLP-Natural%20Language%20Processing-8A2BE2)](https://en.wikipedia.org/wiki/Natural_language_processing/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)

[**Live Application**](https://ai-resume-analyzer-245bdmb7s-acme-4a68.vercel.app/) · [Features](#-features) · [Architecture](#️-system-architecture) · [Tech Stack](#-tech-stack) · [Analysis Engine](#-analysis-engine) · [Quick Start](#-quick-start) · [API Reference](#-api-reference) · [Roadmap](#-roadmap)

</div>

---

## 📄 Overview

**ResumeIQ** is an AI-powered resume analysis platform designed to help job seekers understand how effectively their resumes align with specific job opportunities.

The platform analyzes uploaded PDF resumes against provided job descriptions, extracting relevant information and evaluating how closely a candidate's qualifications match the requirements of a target position.

ResumeIQ focuses on several important dimensions of resume evaluation:

- **ATS Compatibility:** Evaluates resume alignment with job requirements.
- **Skill Matching:** Identifies relevant skills present in the resume.
- **Skill Gap Analysis:** Highlights missing or underrepresented skills.
- **Experience Evaluation:** Assesses relevant professional experience.
- **Education Analysis:** Evaluates educational qualifications against job requirements.
- **Visual Analytics:** Presents analysis results through interactive charts and score indicators.

By combining Natural Language Processing (NLP), automated resume analysis, and an interactive dashboard, ResumeIQ provides candidates with actionable insights for improving their job applications.

> 🚀 **Try it now:** [Launch ResumeIQ](https://ai-resume-analyzer-245bdmb7s-acme-4a68.vercel.app/)

---

## ✨ Features

| | **Feature** | **Description** |
|---|---|---|
| 🤖 | **AI-Powered Resume Analysis** | Extracts and analyzes relevant information from uploaded resumes. |
| 🎯 | **ATS Compatibility Scoring** | Evaluates resume alignment with job descriptions. |
| 📋 | **Job Description Matching** | Compares candidate qualifications against job requirements. |
| 🧠 | **Skill Gap Analysis** | Identifies matching, missing, and relevant skills. |
| 💼 | **Experience Evaluation** | Assesses professional experience against position requirements. |
| 🎓 | **Education Analysis** | Evaluates educational qualifications and their relevance. |
| 📄 | **PDF Resume Upload** | Supports uploading resumes in PDF format. |
| 📊 | **Interactive Dashboard** | Presents resume analysis results in an organized interface. |
| 📈 | **Visual Analytics** | Displays scores and evaluation insights through interactive charts. |
| 💡 | **Improvement Insights** | Highlights opportunities to strengthen resume alignment. |

---

## 🏗️ System Architecture

ResumeIQ follows a frontend-backend architecture that separates the user interface from resume processing and analysis.

The React frontend communicates with the FastAPI backend, which handles resume uploads, job-description processing, and analysis requests.

### Architecture Diagram

```mermaid
flowchart TD
    U["👤 User"] --> F["ResumeIQ React Frontend"]

    F -->|"PDF Resume + Job Description"| API["FastAPI Backend"]

    API --> V["Input Validation"]

    V --> PDF["PDF Text Extraction"]

    PDF --> NLP["NLP Processing"]

    NLP --> A["Resume Analysis Engine"]

    A --> S["Skill Matching"]

    A --> E["Experience Evaluation"]

    A --> EDU["Education Analysis"]

    A --> ATS["ATS Compatibility Scoring"]

    S --> R["Analysis Results"]
    E --> R
    EDU --> R
    ATS --> R

    R --> API

    API -->|"JSON Response"| F

    F --> D["Interactive Analytics Dashboard"]
```

### Application Workflow

1. The user uploads a resume in PDF format.
2. The user provides a target job description.
3. The React frontend sends the resume and job description to the FastAPI backend.
4. The backend processes the uploaded document and extracts relevant information.
5. NLP-based processing analyzes resume content and job requirements.
6. The analysis engine evaluates skills, experience, education, and job alignment.
7. The system generates analysis scores and identifies skill gaps.
8. The backend returns the analysis results.
9. The frontend displays the results through an interactive dashboard.

---

## 🧰 Tech Stack

### Frontend

| **Technology** | **Purpose** |
|---|---|
| React.js | Component-based user interface |
| Vite | Frontend development and build tooling |
| JavaScript | Application functionality |
| Tailwind CSS | Styling and responsive layouts |
| Recharts | Interactive data visualizations |
| Lucide React | Interface icons |

### Backend & AI

| **Technology** | **Purpose** |
|---|---|
| Python | Backend programming language |
| FastAPI | REST API development |
| NLP | Resume and job-description text analysis |
| Machine Learning | Automated analysis and evaluation |

### Deployment

| **Platform** | **Purpose** |
|---|---|
| Vercel | Frontend hosting |
| FastAPI Cloud | Backend API hosting |

---

## 🧠 Analysis Engine

ResumeIQ evaluates resumes across multiple dimensions to provide a structured understanding of candidate-job alignment.

### 1. Resume Processing

The platform accepts PDF resumes and processes their content for further analysis.

```mermaid
flowchart TD
    A["PDF Resume Upload"] --> B["Document Processing"]
    B --> C["Text Extraction"]
    C --> D["Resume Information"]
    D --> E["Analysis Engine"]
```

### 2. Job Description Matching

The platform compares resume information against the requirements of a target job description.

The analysis focuses on identifying relevant qualifications, skills, and experience.

```mermaid
flowchart TD
    A["Resume Content"] --> C["Matching Engine"]
    B["Job Description"] --> C
    C --> D["Requirement Comparison"]
    D --> E["Matching Skills"]
    D --> F["Missing Skills"]
    D --> G["Relevant Experience"]
    E --> H["Analysis Results"]
    F --> H
    G --> H
```

### 3. ATS Compatibility Scoring

ResumeIQ provides an ATS compatibility score to help candidates understand how closely their resumes align with a particular job description.

The score provides an evaluation of resume-job alignment rather than a guarantee of passing a particular company's ATS.

### 4. Skill Gap Analysis

The skill gap analysis identifies:

- Skills already present in the resume.
- Skills matching the job description.
- Required skills missing from the resume.
- Areas where the candidate could strengthen their application.

### 5. Experience & Education Evaluation

ResumeIQ also evaluates professional experience and educational qualifications in relation to the target job requirements.

---

## 📊 Dashboard & Analysis Modules

ResumeIQ presents its analysis through an interactive dashboard.

### Overall Match Score

Displays the overall resume alignment with the supplied job description.

### Skill Match Analysis

Highlights relevant skills and identifies potential skill gaps.

### Experience Score

Provides an assessment of how closely the candidate's experience aligns with the target position.

### Education Score

Evaluates educational qualifications against the job requirements.

### Visual Analytics

Uses Recharts to display analysis results through visual indicators and interactive charts.

### Resume Improvement Insights

Highlights areas where candidates may improve their resumes to better communicate their qualifications.

---

## 📡 API Reference

ResumeIQ uses FastAPI to handle resume analysis requests and backend communication.

**Backend URL:**

[https://ai-resume-analyzer-e130ba4c.fastapicloud.dev](https://ai-resume-analyzer-e130ba4c.fastapicloud.dev)

### API Endpoints

| **Method** | **Endpoint** | **Description** |
|---|---|---|
| `GET` | `/health` | Checks backend availability and health status. |
| `POST` | Analysis endpoint | Processes resume and job-description analysis. |

*The exact analysis endpoint should be confirmed from the deployed backend.*

### Health Check

```http
GET /health
```

Checks whether the backend service is available.

[**Check API Health**](https://ai-resume-analyzer-e130ba4c.fastapicloud.dev/health)

### Interactive API Documentation

FastAPI can automatically generate Swagger documentation.

If enabled, visit:

[**ResumeIQ API Documentation**](https://ai-resume-analyzer-e130ba4c.fastapicloud.dev/docs)

Use the interactive documentation to inspect available endpoints, request parameters, and response schemas.

---

## 🚀 Quick Start

Follow these instructions to run the ResumeIQ frontend locally.

### Prerequisites

- Node.js
- npm
- Git
- Access to a running FastAPI backend

### 1. Clone the Repository

```bash
git clone https://github.com/safi-datascientist/AI-Resume-Analyzer.git

cd AI-Resume-Analyzer
```

### 2. Install Dependencies

```bash
npm install
```

### 3. Configure Environment Variables

Create a `.env` file in the frontend root directory:

```env
VITE_API_URL=https://ai-resume-analyzer-e130ba4c.fastapicloud.dev
```

This variable configures the backend API URL used by the frontend.

### 4. Start the Development Server

```bash
npm run dev
```

The application will be available at:

```text
http://localhost:5173
```

### 5. Build for Production

```bash
npm run build
```

The production-ready files will be generated inside the `dist` directory.

### 6. Preview Production Build

```bash
npm run preview
```

---

## 🔗 Project Links

| **Resource** | **Link** |
|---|---|
| Live Application | [ResumeIQ](https://ai-resume-analyzer-245bdmb7s-acme-4a68.vercel.app/) |
| Backend API | [FastAPI Backend](https://ai-resume-analyzer-e130ba4c.fastapicloud.dev) |
| API Health Check | [Backend Health](https://ai-resume-analyzer-e130ba4c.fastapicloud.dev/health) |
| API Documentation | [Swagger UI](https://ai-resume-analyzer-e130ba4c.fastapicloud.dev/docs) |
| GitHub Repository | [AI Resume Analyzer](https://github.com/safi-datascientist/AI-Resume-Analyzer) |

---

## 🔒 Important Implementation Details

- Resume documents are uploaded in PDF format.
- The backend is responsible for processing and analyzing resume information.
- Job descriptions are used as the reference for resume matching.
- The frontend communicates with the backend through API requests.
- Configure the production API URL through environment variables.
- Configure CORS to allow requests from the deployed frontend.
- Validate uploaded documents and incoming requests.
- Avoid exposing personal resume information in application logs.
- ATS compatibility scores should be treated as estimates, not guarantees of hiring outcomes.

---

## 🚀 Deployment

ResumeIQ uses separate deployment environments for the frontend and backend.

| **Component** | **Platform** |
|---|---|
| Frontend | Vercel |
| Backend API | FastAPI Cloud |
| Resume Processing | FastAPI Backend |
| Analysis Engine | NLP / Machine Learning |

### Production Checklist

- [ ] Verify frontend deployment.
- [ ] Verify backend API availability.
- [ ] Configure the production API URL.
- [ ] Configure CORS for the frontend domain.
- [ ] Test PDF resume uploads.
- [ ] Test job-description matching.
- [ ] Verify skill-gap analysis.
- [ ] Verify experience and education evaluation.
- [ ] Confirm dashboard visualizations display actual API responses.
- [ ] Test invalid and unsupported document uploads.

---

## 🔮 Roadmap

Potential improvements for future versions of ResumeIQ:

- [ ] AI-powered resume improvement suggestions.
- [ ] Resume rewriting and optimization.
- [ ] Multiple resume comparison.
- [ ] Job-specific resume recommendations.
- [ ] Advanced semantic job matching.
- [ ] LinkedIn profile analysis.
- [ ] Resume version management.
- [ ] Resume template recommendations.
- [ ] PDF report generation.
- [ ] Job application tracking.
- [ ] Personalized skill development recommendations.
- [ ] Interview preparation based on skill gaps.
- [ ] Historical analysis and progress tracking.
- [ ] User authentication and saved analysis history.
- [ ] Docker-based deployment.
- [ ] CI/CD pipeline integration.

---

## 🤝 Contributing

Contributions, issues, and feature requests are welcome.

To contribute:

1. Fork the repository.
2. Create a feature branch:

   ```bash
   git checkout -b feature/amazing-feature
   ```

3. Commit your changes:

   ```bash
   git commit -m "Add amazing feature"
   ```

4. Push your branch:

   ```bash
   git push origin feature/amazing-feature
   ```

5. Open a Pull Request.

---

## 📄 License

Distributed under the **MIT License**, if applicable to the repository.

See the `LICENSE` file for details.

---

## 👨‍💻 Author

**Safi Hamid**

Machine Learning & Data Science

- 🌐 **Live Application:** [ResumeIQ](https://ai-resume-analyzer-245bdmb7s-acme-4a68.vercel.app/)
- 💻 **GitHub:** [@safi-datascientist](https://github.com/safi-datascientist)

---

<div align="center">

**If you find ResumeIQ useful, consider giving the project a ⭐**

*ResumeIQ · AI-Powered Resume Intelligence · 2026*

</div>

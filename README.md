# Smart Campus Issue Reporting and Management System

## Project Overview
The Smart Campus Issue Reporting and Management System is an AI-based web application designed to report, manage and track campus-related issues.

Students, faculty and staff can register complaints related to electrical problems, water supply, sanitation, infrastructure and IT facilities.

The system helps administrators manage complaints, assign tasks and monitor complaint status.

## Project Objectives
- Simplify campus complaint registration.
- Categorize complaints using AI.
- Prioritize complaints based on urgency.
- Provide complaint tracking.
- Improve campus issue management.

## Technologies Used
- Frontend: React, Vite
- Backend: Python, FastAPI
- Database: PostgreSQL
- Machine Learning: Scikit-learn
- Dependency Management: pip and npm

## Key Features
- Student, Faculty, Staff and Admin login
- Complaint registration
- Image upload
- AI-based complaint category suggestions
- Complaint priority prediction
- Complaint status tracking
- Admin dashboard
- Staff dashboard

## Repository Structure

```text
r23_a_14_smartcampus/
├── literature_review/
├── code/
├── report/
├── ppt/
├── dataset_links/
├── requirements.txt
└── README.md
```

## Project Setup

### Backend
1. Open the backend folder.
2. Create and activate a Python virtual environment.
3. Install the required dependencies.
4. Configure the database.
5. Run the backend server.

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Backend URL: http://localhost:8000

API Documentation: http://localhost:8000/docs

### Frontend
1. Open the web folder.
2. Install the dependencies.
3. Start the frontend server.

```bash
npm install
npm run dev
```

Frontend URL: http://localhost:5173

## Project Details
- Department: Artificial Intelligence and Machine Learning
- College: PACE Institute of Technology and Sciences
- Academic Year: 2026–2027
- Batch: 14
- Project Guide: Dr. Raghunath Reddy

## Team Members
- Somanaboina Bhagya Sree (23KQ1A6134)
- Shaik Kowsar (23KQ1A6130)
- Tangella Manoj (23KQ1A6160)
- Velagaleti Mark Prasanna Kumar (23KQ1A6162)

## Future Enhancements
- Automated notifications
- Duplicate complaint detection
- Advanced complaint prioritization
- Mobile application support
# Twiggy Genie – AI-Powered Food Ordering Application

*Good food. Smart choices. A little bit of magic.*

## Overview

Twiggy Genie is an AI-powered food ordering application designed to make food discovery and ordering easier and more personalized.

Users can explore restaurants, discover dishes, and get food recommendations based on their dietary preferences, allergens, budget, and location. They can also manage their cart, place orders, and track them in one place.

The goal is to make choosing food simpler by combining AI-powered recommendations with a convenient food ordering experience.

## Live Application

- **Frontend:** https://twiggy-genie-cyan-ten.vercel.app
- **Backend API:** https://twiggy-genie-api-7l4j.onrender.com
- **API Documentation:** https://twiggy-genie-api-7l4j.onrender.com/docs

## Key Features

### User Authentication
- User registration and login.
- Secure password hashing.
- JWT-based authentication.

### Explore Food
- Browse 120 restaurants and 3,000 dishes.
- Search for dishes and explore restaurant menus.
- Filter dishes by city, food type, price, and Jain-friendly options.

### AI Genie
- AI-powered food recommendations using Google Gemini.
- Understands food requests written in natural language.
- Suggests dishes based on location and budget.
- Considers saved dietary preferences and allergens.
- Supports conversational interactions to refine recommendations.

### Personalized Food Preferences
- Choose vegetarian, non-vegetarian, or Jain preferences.
- Add allergens to filter unsuitable dishes.
- Save delivery address.
- Set a default food budget.

### Food Ordering
- Add dishes to the cart and remove them when needed.
- Preview order details before confirmation.
- Place orders and track their status.
- Cancel orders.
- View order history.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, JavaScript, HTML, CSS, Vite |
| Backend | Python, FastAPI |
| Data Validation | Pydantic |
| Database Integration | SQLAlchemy |
| Authentication | JWT |
| AI Integration | Google Gemini API |
| Database | SQLite |
| Deployment | Vercel, Render |

## Project Structure

```text
Twiggy-Genie/
│
├── backend/
│   └── app/
│       ├── core/
│       ├── models/
│       ├── routers/
│       └── services/
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   └── App.css
│   ├── public/
│   └── package.json
│
├── dataset/
│   └── twiggy_genie_v1/
│
├── requirements.txt
└── README.md
```

## Local Setup Instructions

Follow these steps to run Twiggy Genie on your local machine.

### 1. Clone the Repository

```bash
git clone https://github.com/Saiprasannaannapureddy/Twiggy-Genie.git
cd Twiggy-Genie
```

### 2. Set Up the Backend

Create a virtual environment:

```bash
python -m venv venv
```

Activate it using Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Configure your Google Gemini API key using an environment variable named `GEMINI_API_KEY`.

Keep API keys and other sensitive credentials private. Never commit them to GitHub.

Start the backend server:

```bash
uvicorn backend.app.main:app --reload
```

Open the API documentation:

http://127.0.0.1:8000/docs

### 3. Set Up the Frontend

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
npm install
```

Configure `VITE_API_URL` with your backend API URL if required by your environment.

Start the frontend:

```bash
npm run dev
```

Open the local frontend URL displayed in your terminal.

## Security

- Passwords are hashed before storage.
- JWT authentication protects secured endpoints.
- API credentials are managed through environment variables.
- Secret keys should never be exposed in frontend code or committed to GitHub.

## Project Objective

The idea behind Twiggy Genie is to make food discovery more convenient and personalized.

Instead of manually going through multiple restaurant menus, users can describe what they want in natural language and receive recommendations that take their preferences and requirements into account.

By bringing AI-powered recommendations and food ordering together, Twiggy Genie aims to create a smarter and more user-friendly food ordering experience.

---

**Twiggy Genie – Good food. Smart choices. A little bit of magic.**
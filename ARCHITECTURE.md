# Twiggy Genie – System Architecture

## 1. Overview

Twiggy Genie is an AI-powered food ordering application that combines restaurant discovery, personalized food recommendations, and order management.

The application follows a frontend-backend architecture. The React frontend communicates with a Python FastAPI backend through HTTP API requests. The backend handles authentication, user preferences, restaurant and dish data, AI recommendations, and order operations.

## 2. High-Level Architecture

```mermaid
flowchart TD
    A[User] --> B[React Frontend]
    B -->|HTTP API Requests| C[FastAPI Backend]

    C --> D[Authentication]
    C --> E[Restaurant and Menu Services]
    C --> F[AI Genie Service]
    C --> G[Cart and Order Services]
    C --> H[User Profile Services]

    D --> I[(SQLite Database)]
    E --> J[Restaurant and Dish Dataset]
    F --> K[Google Gemini API]
    F --> J
    F --> H
    G --> I
    H --> I
```

## 3. Frontend Architecture

**Technology:** React.js, JavaScript, HTML, CSS, and Vite.

The frontend provides the user interface and communicates with the backend API.

Main responsibilities:

- User registration and login.
- Restaurant and dish discovery.
- Searching and filtering food items.
- AI Genie conversational interface.
- Managing dietary preferences and allergens.
- Shopping cart management.
- Order placement and tracking.

The frontend sends API requests to the backend and displays the returned responses.

**Deployment:** Vercel.

## 4. Backend Architecture

**Technology:** Python and FastAPI.

The backend acts as the central application layer. It processes frontend requests, applies business logic, communicates with the database, and integrates with the AI service.

The backend application is organized into the following areas:

| Module | Responsibility |
|---|---|
| Core | Application configuration and shared functionality |
| Models | Database models and application data structures |
| Routers | API endpoints and request handling |
| Services | Business logic and application operations |

**Data validation:** Pydantic is used to validate API data.

**Database integration:** SQLAlchemy is used for database operations.

**Deployment:** Render.

## 5. Database Architecture

**Database:** SQLite.

The database layer supports application data such as:

- User account information.
- User delivery addresses and food preferences.
- Cart and order information.

SQLAlchemy provides the database integration layer between the backend and SQLite.

## 6. AI Genie Architecture

The AI Genie uses the Google Gemini API to understand natural-language food requests and generate personalized recommendations.

The recommendation process considers:

1. The user's food request.
2. Location and budget requirements.
3. Saved dietary preferences.
4. Allergen information.
5. Restaurant and dish information from the available dataset.

The backend coordinates the AI integration and returns recommendations to the frontend.

## 7. Restaurant and Dish Dataset

Twiggy Genie includes a structured food dataset containing:

- 120 restaurants.
- 3,000 dishes.
- Restaurant locations and categories.
- Dish prices and ratings.
- Food types and Jain-friendly information.
- Spice levels, allergens, and preparation times.

The dataset supports restaurant discovery, menu browsing, filtering, and AI-assisted food recommendations.

## 8. Order Management Flow

The order management process follows these steps:

1. The user selects dishes from the available menu.
2. Selected dishes are added to the cart.
3. The backend validates the cart.
4. The user previews the order details.
5. The user confirms and places the order.
6. The application provides order status and tracking information.
7. Users can view order history or cancel eligible orders.

## 9. Authentication and Security

The application includes:

- Password hashing for secure password storage.
- JWT-based authentication.
- Protected API operations.
- Environment variables for sensitive configuration.
- Backend-side request validation.

The Google Gemini API key and other sensitive credentials should remain on the backend and must not be exposed in frontend code or committed to the repository.

## 10. Deployment Architecture

The application is deployed using separate frontend and backend hosting services.

| Component | Platform |
|---|---|
| Frontend | Vercel |
| Backend API | Render |
| Database | SQLite |
| AI Integration | Google Gemini API |
| Source Code | GitHub |

The frontend communicates with the deployed backend API, while the backend handles application logic and external AI integration.

## 11. Complete Technology Stack

- Frontend: React.js, JavaScript, HTML, CSS, Vite
- Backend: Python, FastAPI
- Validation: Pydantic
- Database integration: SQLAlchemy
- Database: SQLite
- Authentication: JWT
- AI: Google Gemini API
- Deployment: Vercel and Render
- Version control: Git and GitHub

## 12. Conclusion

Twiggy Genie uses a modular frontend-backend architecture to combine personalized food discovery, AI-powered recommendations, and food ordering in one application.

The separation of frontend presentation, backend business logic, database operations, and AI integration makes the application easier to understand, maintain, and extend.
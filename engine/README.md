# Personalized Product Recommendation Engine

## Overview

Backend API for personalized product recommendations using Collaborative Filtering (SVD) and Factorization Machines (FM) with an integrated A/B testing framework.

### Architecture

- **FastAPI** REST API with JWT authentication
- **SQLAlchemy** ORM with SQLite (dev) / MySQL (prod)
- **SVD** (scikit-surprise) for matrix factorization collaborative filtering
- **LightFM** for hybrid factorization machines with item features
- **A/B Testing** with deterministic user assignment and statistical significance testing
- **Multi-threaded** via Uvicorn workers + thread pool for ML inference
- **Dual-stack** IPv4 + IPv6 support

## Quick Start

```bash
# Make the run script executable
chmod +x run.sh

# Start in development mode (auto-reload, single worker)
./run.sh

# Start in production mode (4 workers, no reload)
./run.sh prod

# Seed the database only
./run.sh seed

# Force model retraining
./run.sh train
```

The server starts at `http://localhost:8000`. API documentation is at `/docs` (Swagger) and `/redoc`.

## Default Seed Users

All seed users share password: `password123`

| Username | Email |
|----------|-------|
| ananya | ananya@example.com |
| rahul | rahul@example.com |
| aditya | aditya@example.com |
| ... | (20 users total) |

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Create account |
| POST | `/api/v1/auth/login` | Get JWT tokens |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| GET | `/api/v1/auth/me` | Current user profile |

### Products & Catalog
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/products/` | Paginated listing with filters |
| GET | `/api/v1/products/{id}` | Product detail |
| GET | `/api/v1/products/search/query?q=` | Text search |
| GET | `/api/v1/products/categories` | Category list |

### Cart & Orders
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/products/cart` | Add to cart |
| GET | `/api/v1/products/cart` | View cart |
| DELETE | `/api/v1/products/cart/{id}` | Remove item |
| POST | `/api/v1/products/orders` | Place order |
| GET | `/api/v1/products/orders` | Order history |

### Recommendations
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/recommendations/` | Personalized (A/B routed) |
| GET | `/api/v1/recommendations/popular` | Popularity fallback |
| GET | `/api/v1/recommendations/status` | Model training status |
| POST | `/api/v1/recommendations/retrain` | Force retraining |

### Event Tracking
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/events/track` | Track single event |
| POST | `/api/v1/events/track/batch` | Track batch events |
| GET | `/api/v1/events/history` | User event history |
| GET | `/api/v1/events/stats` | User event stats |

### A/B Testing
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/ab/experiments` | Create experiment |
| GET | `/api/v1/ab/experiments` | List experiments |
| POST | `/api/v1/ab/experiments/{id}/start` | Start experiment |
| GET | `/api/v1/ab/experiments/{id}/results` | Statistical analysis |
| POST | `/api/v1/ab/experiments/{id}/conclude` | Conclude experiment |

### Ratings
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/products/ratings` | Rate a product |

## Configuration

Copy `.env.example` to `.env` and modify:

```bash
cp .env.example .env
```

Key variables:
- `DATABASE_URL` -- database connection string
- `JWT_SECRET_KEY` -- change this in production
- `RETRAIN_INTERVAL_MINUTES` -- model retraining frequency
- `WORKERS` -- number of Uvicorn worker processes

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

## MySQL Setup (Production)

```bash
# Set DATABASE_URL in .env
DATABASE_URL=mysql+pymysql://user:password@localhost:3306/recommendation_db

# Install MySQL driver
pip install pymysql
```

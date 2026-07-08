"""
Synthetic data generator for development and testing.

Generates realistic product catalog, users, ratings, and behavioral events
to bootstrap the recommendation engine without requiring real user data.

Usage:
    python -m app.seeder.seed
"""

import random
import uuid
import logging
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal, engine
from app.models.tables import Base, User, Category, Product, Rating, Event, CartItem, Order, OrderItem
from app.auth.service import hash_password

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Seed Data Definitions
# ---------------------------------------------------------------------------

CATEGORIES = [
    {"name": "Fashion", "slug": "fashion", "icon_url": "/icons/fashion.png"},
    {"name": "Electronics", "slug": "electronics", "icon_url": "/icons/electronics.png"},
    {"name": "Home & Living", "slug": "home-living", "icon_url": "/icons/home.png"},
    {"name": "Beauty", "slug": "beauty", "icon_url": "/icons/beauty.png"},
    {"name": "Sports", "slug": "sports", "icon_url": "/icons/sports.png"},
    {"name": "Books", "slug": "books", "icon_url": "/icons/books.png"},
    {"name": "Toys", "slug": "toys", "icon_url": "/icons/toys.png"},
    {"name": "Grocery", "slug": "grocery", "icon_url": "/icons/grocery.png"},
]

PRODUCTS_BY_CATEGORY = {
    "fashion": [
        ("White Sneakers", "Roadster", 1499, "Classic white sneakers with cushioned sole"),
        ("Black Analog Watch", "Timex", 2199, "Minimalist black dial with leather strap"),
        ("Stylish Backpack", "Wildcraft", 1799, "Durable 30L backpack for daily use"),
        ("Denim Jacket", "Levi's", 2799, "Classic blue denim trucker jacket"),
        ("Cotton Polo T-Shirt", "US Polo", 899, "Comfortable fit cotton polo"),
        ("Slim Fit Chinos", "Allen Solly", 1299, "Stretch cotton slim fit trousers"),
        ("Running Shoes", "Nike", 4999, "Lightweight mesh running shoes"),
        ("Formal Shirt", "Van Heusen", 1599, "Wrinkle-free cotton formal shirt"),
        ("Leather Belt", "Woodland", 799, "Genuine leather reversible belt"),
        ("Aviator Sunglasses", "Ray-Ban", 5499, "Classic gold frame aviator"),
    ],
    "electronics": [
        ("Wireless Earbuds", "boAt", 1999, "Bluetooth 5.2 TWS earbuds with ANC"),
        ("Smartphone 128GB", "Samsung", 14999, "6.5 inch AMOLED, 48MP camera"),
        ("Laptop 15.6 inch", "HP", 45999, "i5 12th Gen, 8GB RAM, 512GB SSD"),
        ("Power Bank 20000mAh", "Anker", 1799, "Fast charging portable charger"),
        ("Smart Watch", "Noise", 2499, "SpO2, heart rate, 7-day battery"),
        ("Bluetooth Speaker", "JBL", 3499, "Waterproof portable speaker"),
        ("USB-C Hub", "Anker", 2199, "7-in-1 USB-C adapter"),
        ("Webcam 1080p", "Logitech", 3999, "Full HD webcam with autofocus"),
        ("Mechanical Keyboard", "HyperX", 4999, "RGB backlit Cherry MX switches"),
        ("Wireless Mouse", "Logitech", 1299, "Ergonomic wireless mouse"),
    ],
    "home-living": [
        ("Table Lamp", "Philips", 1299, "LED desk lamp with adjustable brightness"),
        ("Cotton Bedsheet Set", "Trident", 899, "King size 200TC cotton set"),
        ("Ceramic Dinner Set", "Larah", 2499, "21-piece bone china set"),
        ("Wall Clock", "Casio", 999, "Silent sweep analog wall clock"),
        ("Storage Organizer", "Solimo", 599, "3-shelf fabric organizer"),
        ("Scented Candles Set", "Ekam", 799, "Pack of 6 soy wax candles"),
        ("Throw Pillow Covers", "STITCHNEST", 499, "Set of 5 velvet covers"),
        ("Kitchen Scale", "HealthSense", 699, "Digital weighing scale 10kg"),
        ("Vacuum Cleaner", "Eureka Forbes", 7999, "1200W wet and dry vacuum"),
        ("Air Purifier", "Mi", 9999, "HEPA filter, covers 484 sq ft"),
    ],
    "beauty": [
        ("UV Protected Sunglasses", "Fastrack", 1299, "Polarized UV400 lenses"),
        ("Face Wash 150ml", "Himalaya", 199, "Neem purifying face wash"),
        ("Hair Dryer 1800W", "Philips", 1599, "Professional hair dryer"),
        ("Moisturizer 200ml", "Cetaphil", 699, "Daily moisturizing lotion"),
        ("Perfume 100ml", "Denver", 499, "Long-lasting eau de parfum"),
        ("Lipstick Set", "Maybelline", 899, "Set of 3 matte finish"),
        ("Beard Trimmer", "Philips", 1499, "Cordless with 20 length settings"),
        ("Sunscreen SPF50", "Neutrogena", 599, "Ultra-light dry-touch sunscreen"),
        ("Nail Polish Set", "Lakme", 399, "Set of 5 trendy shades"),
        ("Eye Cream 15ml", "Olay", 999, "Retinol-infused eye cream"),
    ],
    "sports": [
        ("Yoga Mat 6mm", "Boldfit", 599, "Anti-slip TPE yoga mat"),
        ("Dumbbells 5kg Pair", "Protoner", 999, "PVC coated hex dumbbells"),
        ("Resistance Bands Set", "Boldfit", 499, "Set of 5 latex bands"),
        ("Cricket Bat", "SG", 2999, "English willow grade 2"),
        ("Football Size 5", "Nivia", 699, "PU training football"),
        ("Cycling Gloves", "Probiker", 399, "Half-finger padded gloves"),
        ("Protein Shaker 700ml", "Boldfit", 299, "BPA-free with mixing ball"),
        ("Skipping Rope", "Adidas", 499, "Adjustable length with counter"),
        ("Sports Shoes", "Puma", 2999, "Lightweight mesh training shoes"),
        ("Badminton Racket", "Yonex", 1499, "Isometric head shape"),
    ],
    "books": [
        ("Atomic Habits", "James Clear", 399, "Build good habits, break bad ones"),
        ("Sapiens", "Yuval Harari", 499, "A brief history of humankind"),
        ("Deep Work", "Cal Newport", 349, "Rules for focused success"),
        ("The Psychology of Money", "Morgan Housel", 299, "Timeless lessons on wealth"),
        ("Ikigai", "Hector Garcia", 249, "The Japanese secret to a long life"),
        ("Rich Dad Poor Dad", "Robert Kiyosaki", 299, "Financial literacy classic"),
        ("Think and Grow Rich", "Napoleon Hill", 199, "Classic success principles"),
        ("The Alchemist", "Paulo Coelho", 299, "A journey of self-discovery"),
        ("Zero to One", "Peter Thiel", 399, "Notes on startups"),
        ("Designing Data Apps", "Martin Kleppmann", 2999, "Distributed systems guide"),
    ],
    "toys": [
        ("LEGO Classic Set", "LEGO", 2499, "900-piece creative brick set"),
        ("Remote Control Car", "Hot Wheels", 1299, "1:18 scale RC car"),
        ("Board Game Collection", "Funskool", 899, "5-in-1 strategy games"),
        ("Rubik's Cube 3x3", "Rubik's", 399, "Original speed cube"),
        ("Nerf Blaster", "Nerf", 1499, "Elite 2.0 with 20 darts"),
        ("Play-Doh Set", "Hasbro", 599, "10-color creative set"),
        ("Telescope Kids", "National Geographic", 1999, "50mm refractor telescope"),
        ("Chess Set Wooden", "Chessbase", 799, "Tournament standard wooden set"),
        ("Art Supply Kit", "Faber-Castell", 1299, "72-piece premium art set"),
        ("Science Lab Kit", "Einstein Box", 999, "30 experiments for ages 8+"),
    ],
    "grocery": [
        ("Basmati Rice 5kg", "India Gate", 599, "Premium aged basmati"),
        ("Olive Oil 1L", "Figaro", 649, "Extra virgin cold-pressed"),
        ("Green Tea 100 bags", "Lipton", 349, "Natural green tea bags"),
        ("Dark Chocolate 200g", "Amul", 199, "55% cocoa dark chocolate"),
        ("Honey 500g", "Dabur", 249, "Pure natural honey"),
        ("Oats 1kg", "Quaker", 199, "Whole grain rolled oats"),
        ("Peanut Butter 1kg", "MuscleBlaze", 449, "Natural crunchy peanut butter"),
        ("Coffee Beans 500g", "Blue Tokai", 799, "Single origin arabica"),
        ("Mixed Nuts 500g", "Happilo", 599, "Premium dry fruits mix"),
        ("Protein Bar Box", "RiteBite", 899, "Box of 12 protein bars"),
    ],
}

USERS = [
    {"username": "ananya", "email": "ananya@example.com", "first_name": "Ananya", "last_name": "Sharma"},
    {"username": "rahul", "email": "rahul@example.com", "first_name": "Rahul", "last_name": "Kumar"},
    {"username": "priya", "email": "priya@example.com", "first_name": "Priya", "last_name": "Patel"},
    {"username": "arjun", "email": "arjun@example.com", "first_name": "Arjun", "last_name": "Singh"},
    {"username": "diya", "email": "diya@example.com", "first_name": "Diya", "last_name": "Gupta"},
    {"username": "vikram", "email": "vikram@example.com", "first_name": "Vikram", "last_name": "Reddy"},
    {"username": "sneha", "email": "sneha@example.com", "first_name": "Sneha", "last_name": "Iyer"},
    {"username": "aditya", "email": "aditya@example.com", "first_name": "Aditya", "last_name": "Aman"},
    {"username": "kavya", "email": "kavya@example.com", "first_name": "Kavya", "last_name": "Nair"},
    {"username": "rohan", "email": "rohan@example.com", "first_name": "Rohan", "last_name": "Joshi"},
    {"username": "meera", "email": "meera@example.com", "first_name": "Meera", "last_name": "Das"},
    {"username": "karan", "email": "karan@example.com", "first_name": "Karan", "last_name": "Verma"},
    {"username": "isha", "email": "isha@example.com", "first_name": "Isha", "last_name": "Mishra"},
    {"username": "nikhil", "email": "nikhil@example.com", "first_name": "Nikhil", "last_name": "Bhat"},
    {"username": "simran", "email": "simran@example.com", "first_name": "Simran", "last_name": "Kaur"},
    {"username": "dev", "email": "dev@example.com", "first_name": "Dev", "last_name": "Chopra"},
    {"username": "neha", "email": "neha@example.com", "first_name": "Neha", "last_name": "Saxena"},
    {"username": "akash", "email": "akash@example.com", "first_name": "Akash", "last_name": "Tiwari"},
    {"username": "pooja", "email": "pooja@example.com", "first_name": "Pooja", "last_name": "Jain"},
    {"username": "saurabh", "email": "saurabh@example.com", "first_name": "Saurabh", "last_name": "Pandey"},
]

DEFAULT_PASSWORD = "password123"  # All seed users share this password for dev convenience


def seed_database():
    """Populate the database with synthetic data."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # Skip if data already exists
        if db.query(User).count() > 0:
            logger.info("Database already seeded, skipping")
            return

        logger.info("Seeding database...")

        # 1. Categories
        cat_map = {}
        for cat in CATEGORIES:
            c = Category(name=cat["name"], slug=cat["slug"], icon_url=cat["icon_url"])
            db.add(c)
            db.flush()
            cat_map[cat["slug"]] = c.id
        logger.info("Seeded %d categories", len(CATEGORIES))

        # 2. Products
        product_ids = []
        for slug, products in PRODUCTS_BY_CATEGORY.items():
            cat_id = cat_map.get(slug)
            for name, brand, price, desc in products:
                p = Product(
                    name=name, description=desc, price=price, brand=brand,
                    category_id=cat_id, image_url=f"/images/{slug}/{name.lower().replace(' ', '_')}.jpg",
                    stock_quantity=random.randint(10, 200),
                    avg_rating=round(random.uniform(3.5, 4.8), 1),
                    rating_count=random.randint(5, 500),
                )
                db.add(p)
                db.flush()
                product_ids.append(p.id)
        logger.info("Seeded %d products", len(product_ids))

        # 3. Users
        user_ids = []
        hashed = hash_password(DEFAULT_PASSWORD)
        for u in USERS:
            user = User(
                username=u["username"], email=u["email"],
                password_hash=hashed,
                first_name=u["first_name"], last_name=u["last_name"],
            )
            db.add(user)
            db.flush()
            user_ids.append(user.id)
        logger.info("Seeded %d users", len(user_ids))

        # 4. Ratings (each user rates 15-40 random products)
        rating_count = 0
        for uid in user_ids:
            n_ratings = random.randint(15, 40)
            rated_products = random.sample(product_ids, min(n_ratings, len(product_ids)))
            for pid in rated_products:
                r = Rating(
                    user_id=uid, product_id=pid,
                    rating=round(random.uniform(1.0, 5.0), 1),
                    created_at=datetime.now(timezone.utc) - timedelta(days=random.randint(1, 90)),
                )
                db.add(r)
                rating_count += 1
        logger.info("Seeded %d ratings", rating_count)

        # 5. Behavioral Events
        event_types = ["view", "click", "add_to_cart", "purchase"]
        devices = ["mobile", "desktop", "tablet"]
        event_count = 0
        for uid in user_ids:
            session_id = uuid.uuid4().hex[:16]
            n_events = random.randint(30, 100)
            for _ in range(n_events):
                pid = random.choice(product_ids)
                etype = random.choices(event_types, weights=[50, 30, 12, 8], k=1)[0]
                ev = Event(
                    user_id=uid, product_id=pid,
                    event_type=etype,
                    session_id=session_id if random.random() > 0.3 else uuid.uuid4().hex[:16],
                    device=random.choice(devices),
                    duration_seconds=random.randint(2, 300) if etype == "view" else None,
                    timestamp=datetime.now(timezone.utc) - timedelta(
                        days=random.randint(0, 60),
                        hours=random.randint(0, 23),
                        minutes=random.randint(0, 59),
                    ),
                )
                db.add(ev)
                event_count += 1

            # Also some search events
            search_queries = ["sneakers", "watch", "laptop", "book", "earbuds", "jacket", "protein"]
            for _ in range(random.randint(3, 10)):
                ev = Event(
                    user_id=uid, product_id=None,
                    event_type="search",
                    search_query=random.choice(search_queries),
                    session_id=session_id,
                    device=random.choice(devices),
                    timestamp=datetime.now(timezone.utc) - timedelta(days=random.randint(0, 30)),
                )
                db.add(ev)
                event_count += 1

        logger.info("Seeded %d events", event_count)

        db.commit()
        logger.info("Database seeding complete")

    except Exception as e:
        db.rollback()
        logger.error("Seeding failed: %s", e)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    seed_database()

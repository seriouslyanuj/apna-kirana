from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Category, Product


CATEGORIES = [
    ("अनाज, आटा और दालें", "Grains, Flour & Pulses", "grains"),
    ("तेल, घी और रसोई का सामान", "Oil, Ghee & Cooking Essentials", "oils"),
    ("मसाले", "Spices & Masala", "spices"),
    ("चीनी, नमक और गुड़", "Sugar, Salt & Jaggery", "basics"),
    ("रोज़मर्रा का सामान", "Daily Essentials", "essentials"),
    ("दूध और नाश्ते का सामान", "Dairy & Breakfast", "dairy"),
    ("बिस्कुट, नमकीन और मिठाई", "Biscuits, Snacks & Sweets", "snacks"),
    ("चाय, कॉफी और पेय", "Tea, Coffee & Beverages", "beverages"),
    ("पैकेट और झटपट बनने वाला खाना", "Packaged & Instant Food", "instant-food"),
    ("सौंदर्य और श्रृंगार का सामान", "Beauty & Cosmetics", "beauty"),
    ("व्यक्तिगत देखभाल और स्वच्छता", "Personal Care & Hygiene", "personal-care"),
    ("बालों और त्वचा की देखभाल", "Hair & Skin Care", "hair-skin"),
    ("घर और फर्श की सफाई", "Home & Floor Cleaning", "home-cleaning"),
    ("शौचालय और बाथरूम की सफाई", "Toilet & Bathroom Cleaning", "toilet-cleaning"),
    ("कपड़ों की धुलाई", "Laundry & Fabric Care", "laundry"),
    ("बर्तन और रसोई की सफाई", "Kitchen & Dishwashing", "dishwashing"),
    ("बच्चों की देखभाल", "Baby Care", "baby-care"),
    ("पूजा का सामान", "Pooja Essentials", "pooja"),
    ("मेवे और सूखे फल", "Dry Fruits & Nuts", "dry-fruits"),
    ("फल और सब्जियाँ", "Fruits & Vegetables", "produce"),
    ("स्टेशनरी और उपयोगी सामान", "Stationery & Utilities", "stationery"),
    ("अन्य सामान", "Other Products", "other"),
]


def seed_categories(db: Session) -> None:
    for order, (name_hi, name_en, slug) in enumerate(CATEGORIES, start=1):
        category = db.scalar(select(Category).where(Category.slug == slug))
        if category is None:
            db.add(Category(name_hi=name_hi, name_en=name_en, slug=slug, display_order=order, is_featured=order <= 8))
    db.commit()


def seed_demo_products(db: Session) -> None:
    seed_categories(db)
    if db.scalar(select(Product.id).limit(1)) is not None:
        return
    category_ids = {
        slug: db.scalar(select(Category.id).where(Category.slug == slug))
        for slug in ("grains", "oils", "personal-care")
    }
    db.add_all([
        Product(name_en="Wheat Flour", name_hi="गेहूँ का आटा", slug="wheat-flour", category_id=category_ids["grains"], sku="AK-FLOUR-1", pack_size="1", unit="kg", price_paise=5200, mrp_paise=5500, stock=40, status="published", is_featured=True),
        Product(name_en="Mustard Oil", name_hi="सरसों का तेल", slug="mustard-oil", category_id=category_ids["oils"], sku="AK-OIL-1", pack_size="1", unit="litre", price_paise=18500, mrp_paise=19500, stock=25, status="published", is_featured=True),
        Product(name_en="Bath Soap", name_hi="नहाने का साबुन", slug="bath-soap", category_id=category_ids["personal-care"], sku="AK-SOAP-1", pack_size="1", unit="piece", price_paise=3000, mrp_paise=3500, stock=50, status="published", is_featured=True),
    ])
    db.commit()

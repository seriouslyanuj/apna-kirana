from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DevLoginRequest(StrictSchema):
    email: EmailStr
    name: str | None = Field(default=None, min_length=1, max_length=255)
    guest_key: str | None = Field(default=None, min_length=16, max_length=64)


class GoogleLoginRequest(StrictSchema):
    guest_key: str | None = Field(default=None, min_length=16, max_length=64)
    return_to: Literal["/account", "/account/orders", "/checkout"] | None = None


class EmailLoginStart(StrictSchema):
    email: EmailStr
    locale: Literal["hi", "en"] = "hi"


class EmailLoginVerify(StrictSchema):
    email: EmailStr
    code: str = Field(pattern=r"^[0-9]{6}$")
    guest_key: str | None = Field(default=None, min_length=16, max_length=64)


class ShopkeeperGrant(StrictSchema):
    email: EmailStr


class ProfileUpdate(StrictSchema):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    phone: str | None = None
    locale: Literal["hi", "en"] | None = None

    @field_validator("phone")
    @classmethod
    def validate_indian_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        digits = "".join(ch for ch in value if ch.isdigit())
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if len(digits) != 10 or digits[0] not in "6789":
            raise ValueError("Enter a valid Indian mobile number")
        if any(ch not in "0123456789" for ch in value if ch not in "+ -()"):
            raise ValueError("Enter a valid Indian mobile number")
        return f"+91{digits}"


class CategoryCreate(StrictSchema):
    name_en: str = Field(min_length=1, max_length=255)
    name_hi: str = Field(min_length=1, max_length=255)
    slug: str | None = Field(default=None, min_length=1, max_length=255)
    parent_id: int | None = Field(default=None, gt=0)
    display_order: int = Field(default=0, ge=0)
    is_featured: bool = False
    is_active: bool = True
    image_url: str | None = Field(default=None, max_length=500)


class ProductEdit(StrictSchema):
    name_en: str = Field(min_length=1, max_length=255)
    name_hi: str | None = Field(default=None, max_length=255)
    slug: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: int = Field(gt=0)
    brand: str | None = Field(default=None, max_length=255)
    search_aliases: str | None = Field(default=None, max_length=500)
    description_en: str | None = Field(default=None, max_length=2000)
    description_hi: str | None = Field(default=None, max_length=2000)
    pack_size: str = Field(min_length=1, max_length=64)
    unit: Literal["piece", "packet", "bottle", "box", "dozen", "g", "kg", "ml", "litre"]
    price_paise: int = Field(ge=0)
    mrp_paise: int | None = Field(default=None, ge=0)
    purchase_cost_paise: int | None = Field(default=None, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)
    sku: str | None = Field(default=None, max_length=64)
    barcode: str | None = Field(default=None, max_length=64)
    image_url: str | None = Field(default=None, max_length=500)
    status: Literal["draft", "published"] = "draft"
    is_featured: bool = False


class ProductCreate(ProductEdit):
    stock: int = Field(ge=0)


class CartItemCreate(StrictSchema):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, gt=0, le=10000)


class CartItemUpdate(StrictSchema):
    quantity: int = Field(gt=0, le=10000)


class AddressCreate(StrictSchema):
    label: str = Field(default="Home", min_length=1, max_length=50)
    recipient_name: str = Field(min_length=2, max_length=255)
    recipient_phone: str = Field(min_length=10, max_length=20)
    village: str = Field(min_length=1, max_length=255)
    mohalla: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=255)
    district: str | None = Field(default=None, max_length=255)
    state: str | None = Field(default=None, max_length=255)
    pin_code: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    instructions: str | None = Field(default=None, max_length=1000)
    is_default: bool = False


class AddressUpdate(StrictSchema):
    label: str | None = Field(default=None, min_length=1, max_length=50)
    recipient_name: str | None = Field(default=None, min_length=2, max_length=255)
    recipient_phone: str | None = Field(default=None, min_length=10, max_length=20)
    village: str | None = Field(default=None, min_length=1, max_length=255)
    mohalla: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=255)
    district: str | None = Field(default=None, max_length=255)
    state: str | None = Field(default=None, max_length=255)
    pin_code: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    instructions: str | None = Field(default=None, max_length=1000)
    is_default: bool | None = None


class CheckoutLine(StrictSchema):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=10000)


class CheckoutQuote(StrictSchema):
    subtotal_paise: int = Field(ge=0)
    delivery_fee_paise: int = Field(ge=0)
    total_paise: int = Field(ge=0)
    delivery_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    delivery_start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    delivery_end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    unit_prices: dict[int, int] | None = None


class CheckoutRequest(StrictSchema):
    address_id: int = Field(gt=0)
    idempotency_key: str = Field(min_length=16, max_length=64)
    items: list[CheckoutLine] = Field(min_length=1, max_length=100)
    expected_quote: CheckoutQuote | None = None

    @field_validator("items")
    @classmethod
    def validate_items(cls, items: list[CheckoutLine]) -> list[CheckoutLine]:
        cleaned: dict[int, int] = {}
        for item in items:
            cleaned[item.product_id] = cleaned.get(item.product_id, 0) + item.quantity
        if any(quantity > 10000 for quantity in cleaned.values()):
            raise ValueError("Combined item quantity exceeds the maximum")
        return [CheckoutLine(product_id=key, quantity=cleaned[key]) for key in sorted(cleaned)]


class InventoryAdjustment(StrictSchema):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    reason: Literal["sale", "restock", "adjustment", "damaged", "expired"]
    operation_key: str | None = Field(default=None, min_length=16, max_length=64)


class OrderStatusUpdate(StrictSchema):
    status: Literal["CONFIRMED", "PACKING", "READY_FOR_DELIVERY", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED", "DELIVERY_FAILED", "RESCHEDULED"]
    note: str | None = Field(default=None, max_length=1000)


class PaymentCreate(StrictSchema):
    amount_paise: int = Field(gt=0)
    method: Literal["cash", "upi", "other"]
    operation_key: str = Field(min_length=16, max_length=64)
    reference: str | None = Field(default=None, max_length=255)


class RefundCreate(StrictSchema):
    receipt_id: int = Field(gt=0)
    amount_paise: int = Field(gt=0)
    method: Literal["cash", "upi"]
    operation_key: str = Field(min_length=16, max_length=64)
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def check_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A refund reason is required")
        return value.strip()


class RefundConfirmation(StrictSchema):
    reference: str | None = Field(default=None, max_length=255)


class DeliveryBatchCreate(StrictSchema):
    delivery_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class DeliverySequence(StrictSchema):
    order_ids: list[int] = Field(min_length=1, max_length=10000)


class DeliveryFailure(StrictSchema):
    reason: Literal["customer_unavailable", "incorrect_address", "unable_to_contact", "customer_refused", "payment_issue", "other"]
    note: str | None = Field(default=None, max_length=1000)


class OfflineSaleItemInput(StrictSchema):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class OfflineSaleCreate(StrictSchema):
    operation_key: str = Field(min_length=16, max_length=64)
    items: list[OfflineSaleItemInput] = Field(min_length=1, max_length=100)


class StoreSettingsUpdate(StrictSchema):
    store_name: str | None = Field(default=None, min_length=2, max_length=255)
    shop_phone: str | None = Field(default=None, max_length=20)
    shop_village: str | None = Field(default=None, max_length=255)
    serviceable_villages: list[str] | None = Field(default=None, max_length=100)
    serviceable_pin_codes: list[str] | None = Field(default=None, max_length=100)
    delivery_fee_paise: int | None = Field(default=None, ge=0)
    minimum_order_paise: int | None = Field(default=None, ge=0)
    free_delivery_threshold_paise: int | None = Field(default=None, ge=0)
    opening_time: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    closing_time: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    order_cutoff_time: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    delivery_start_time: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    delivery_end_time: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    operational_days: list[int] | None = Field(default=None, max_length=7)
    holidays: list[str] | None = Field(default=None, max_length=366)
    max_daily_orders: int | None = Field(default=None, gt=0, le=10000)
    online_orders_enabled: bool | None = None

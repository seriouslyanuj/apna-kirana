# Database

The schema includes users, roles, addresses, verification codes, categories, products, carts, orders, payments, delivery batches and delivery batch assignments.

Monetary values use integer paise. Timestamps are UTC. The initial MVP uses one store but `store_id` may be added without changing public APIs.

## Core relationships

```mermaid
erDiagram
    USERS ||--o{ ADDRESSES : has
    USERS ||--o{ ORDERS : places
    CATEGORIES ||--o{ PRODUCTS : contains
    USERS ||--o{ CARTS : owns
    CARTS ||--o{ CART_ITEMS : contains
    PRODUCTS ||--o{ CART_ITEMS : included
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o{ PAYMENTS : receives
    DELIVERY_BATCHES ||--o{ DELIVERY_BATCH_ORDERS : includes
    ORDERS ||--o| DELIVERY_BATCH_ORDERS : assigned
```

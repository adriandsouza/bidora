"""Frozen initial PostgreSQL schema, including pgvector."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        "\nCREATE TABLE users (\n\tid SERIAL NOT NULL, \n\temail VARCHAR(254) NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tpassword_hash VARCHAR(512) NOT NULL, \n\trole VARCHAR(10) NOT NULL, \n\ttoken_version INTEGER NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (role IN ('BUYER','ADMIN')), \n\tUNIQUE (email)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE categories (\n\tid SERIAL NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (name)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE products (\n\tid SERIAL NOT NULL, \n\tcategory_id INTEGER NOT NULL, \n\ttitle VARCHAR(200) NOT NULL, \n\tdescription VARCHAR NOT NULL, \n\tspecifications JSONB NOT NULL, \n\ttags JSONB NOT NULL, \n\tprice NUMERIC(12, 2) NOT NULL, \n\tstock INTEGER NOT NULL, \n\tlisting_type VARCHAR(30) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (price > 0), \n\tCHECK (stock >= 0), \n\tCHECK (listing_type IN ('FIXED_PRICE','AUCTION','AUCTION_WITH_BUY_NOW')), \n\tFOREIGN KEY(category_id) REFERENCES categories (id)\n)\n\n"
    )
    op.execute("CREATE INDEX ix_products_category_id ON products (category_id)")
    op.execute("CREATE INDEX ix_products_price ON products (price)")
    op.execute("CREATE INDEX ix_products_created_at ON products (created_at)")
    op.execute(
        "\nCREATE TABLE carts (\n\tid SERIAL NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (user_id), \n\tFOREIGN KEY(user_id) REFERENCES users (id)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE product_images (\n\tid SERIAL NOT NULL, \n\tproduct_id INTEGER NOT NULL, \n\tpath VARCHAR(300) NOT NULL, \n\talt VARCHAR(200) NOT NULL, \n\tposition INTEGER NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE\n)\n\n"
    )
    op.execute("CREATE INDEX ix_product_images_product_id ON product_images (product_id)")
    op.execute(
        "\nCREATE TABLE auctions (\n\tid SERIAL NOT NULL, \n\tproduct_id INTEGER NOT NULL, \n\tstatus VARCHAR(12) NOT NULL, \n\tstart_time TIMESTAMP WITH TIME ZONE NOT NULL, \n\tend_time TIMESTAMP WITH TIME ZONE NOT NULL, \n\tstarting_price NUMERIC(12, 2) NOT NULL, \n\tminimum_increment NUMERIC(12, 2) NOT NULL, \n\treserve_price NUMERIC(12, 2), \n\thighest_bid NUMERIC(12, 2), \n\thighest_bidder_id INTEGER, \n\trevision INTEGER NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (end_time > start_time), \n\tCHECK (starting_price > 0), \n\tCHECK (minimum_increment > 0), \n\tCHECK (reserve_price IS NULL OR reserve_price >= starting_price), \n\tCHECK (highest_bid IS NULL OR highest_bid >= starting_price), \n\tCHECK ((highest_bid IS NULL) = (highest_bidder_id IS NULL)), \n\tCHECK (status IN ('OPEN','SOLD','NO_SALE')), \n\tUNIQUE (product_id), \n\tFOREIGN KEY(product_id) REFERENCES products (id), \n\tFOREIGN KEY(highest_bidder_id) REFERENCES users (id)\n)\n\n"
    )
    op.execute(
        "CREATE INDEX ix_auctions_open_deadline ON auctions (end_time) WHERE status = 'OPEN'"
    )
    op.execute(
        "\nCREATE TABLE cart_items (\n\tid SERIAL NOT NULL, \n\tcart_id INTEGER NOT NULL, \n\tproduct_id INTEGER NOT NULL, \n\tquantity INTEGER NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (cart_id, product_id), \n\tCHECK (quantity BETWEEN 1 AND 99), \n\tFOREIGN KEY(cart_id) REFERENCES carts (id) ON DELETE CASCADE, \n\tFOREIGN KEY(product_id) REFERENCES products (id)\n)\n\n"
    )
    op.execute("CREATE INDEX ix_cart_items_cart_id ON cart_items (cart_id)")
    op.execute(
        "\nCREATE TABLE product_embeddings (\n\tproduct_id INTEGER NOT NULL, \n\tmodel VARCHAR(300) NOT NULL, \n\tfingerprint VARCHAR(64) NOT NULL, \n\tvector VECTOR NOT NULL, \n\tPRIMARY KEY (product_id), \n\tFOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE\n)\n\n"
    )
    op.execute("CREATE INDEX ix_product_embeddings_model ON product_embeddings (model)")
    op.execute(
        "\nCREATE TABLE bids (\n\tid SERIAL NOT NULL, \n\tauction_id INTEGER NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\tamount NUMERIC(12, 2) NOT NULL, \n\trequest_key VARCHAR(100) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT clock_timestamp() NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (auction_id, amount), \n\tUNIQUE (auction_id, user_id, request_key), \n\tCHECK (amount > 0), \n\tFOREIGN KEY(auction_id) REFERENCES auctions (id), \n\tFOREIGN KEY(user_id) REFERENCES users (id)\n)\n\n"
    )
    op.execute("CREATE INDEX ix_bids_user_id ON bids (user_id)")
    op.execute("CREATE INDEX ix_bids_auction_id ON bids (auction_id)")
    op.execute(
        "\nCREATE TABLE orders (\n\tid SERIAL NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\tauction_id INTEGER, \n\trequest_key VARCHAR(100) NOT NULL, \n\tstatus VARCHAR(20) NOT NULL, \n\tcurrency VARCHAR(3) NOT NULL, \n\ttotal NUMERIC(12, 2) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (user_id, request_key), \n\tCHECK (total > 0), \n\tCHECK (status IN ('PENDING_PAYMENT','PAID')), \n\tFOREIGN KEY(user_id) REFERENCES users (id), \n\tUNIQUE (auction_id), \n\tFOREIGN KEY(auction_id) REFERENCES auctions (id)\n)\n\n"
    )
    op.execute("CREATE INDEX ix_orders_user_id ON orders (user_id)")
    op.execute(
        "\nCREATE TABLE order_items (\n\tid SERIAL NOT NULL, \n\torder_id INTEGER NOT NULL, \n\tproduct_id INTEGER NOT NULL, \n\tauction_id INTEGER, \n\ttitle VARCHAR(200) NOT NULL, \n\tquantity INTEGER NOT NULL, \n\tunit_price NUMERIC(12, 2) NOT NULL, \n\tPRIMARY KEY (id), \n\tCHECK (quantity > 0), \n\tCHECK (unit_price > 0), \n\tFOREIGN KEY(order_id) REFERENCES orders (id), \n\tFOREIGN KEY(product_id) REFERENCES products (id), \n\tUNIQUE (auction_id), \n\tFOREIGN KEY(auction_id) REFERENCES auctions (id)\n)\n\n"
    )
    op.execute("CREATE INDEX ix_order_items_order_id ON order_items (order_id)")


def downgrade():
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("bids")
    op.drop_table("product_images")
    op.drop_table("product_embeddings")
    op.drop_table("cart_items")
    op.drop_table("auctions")
    op.drop_table("products")
    op.drop_table("carts")
    op.drop_table("users")
    op.drop_table("categories")

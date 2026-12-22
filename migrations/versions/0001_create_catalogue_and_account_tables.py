"""Create catalogue and account tables

Revision ID: 0001
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('restaurants',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('city', sa.Text(), nullable=False),
        sa.Column('cuisine', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('lat', sa.Float(), nullable=False),
        sa.Column('lng', sa.Float(), nullable=False),
        sa.Column('rating', sa.Float(), nullable=False),
        sa.Column('open_hours', sa.Text(), nullable=False),
        sa.Column('is_open', sa.Boolean(), nullable=False),
        sa.Column('price_band', sa.Integer(), nullable=False),
        sa.CheckConstraint('lat BETWEEN -90 AND 90', name='ck_restaurants_lat'),
        sa.CheckConstraint('lng BETWEEN -180 AND 180', name='ck_restaurants_lng'),
        sa.CheckConstraint('price_band BETWEEN 1 AND 4', name='ck_restaurants_price_band'),
        sa.CheckConstraint('rating BETWEEN 0 AND 5', name='ck_restaurants_rating'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_restaurants_city_cuisine', 'restaurants', ['city', 'cuisine'], unique=False)
    op.create_table('users',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('email', sa.String(length=254), nullable=True),
        sa.Column('password_hash', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('(email IS NULL) = (password_hash IS NULL)', name='ck_users_credentials'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email', name='uq_users_email'),
    )
    op.create_table('auth_sessions',
        sa.Column('token_digest', sa.String(length=64), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('token_digest'),
    )
    op.create_index(op.f('ix_auth_sessions_expires_at'), 'auth_sessions', ['expires_at'], unique=False)
    op.create_index(op.f('ix_auth_sessions_user_id'), 'auth_sessions', ['user_id'], unique=False)
    op.create_table('carts',
        sa.Column('owner_id', sa.Uuid(), nullable=False),
        sa.Column('revision', sa.Integer(), server_default='0', nullable=False),
        sa.CheckConstraint('revision >= 0', name='ck_carts_revision'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('owner_id'),
    )
    op.create_table('dishes',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('restaurant_id', sa.String(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('veg_type', sa.Text(), nullable=False),
        sa.Column('jain_friendly', sa.Boolean(), nullable=False),
        sa.Column('spice_level', sa.Integer(), nullable=False),
        sa.Column('allergens', postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('prep_minutes', sa.Integer(), nullable=False),
        sa.Column('rating', sa.Float(), nullable=False),
        sa.CheckConstraint("NOT jain_friendly OR veg_type = 'veg'", name='ck_dishes_jain_veg'),
        sa.CheckConstraint("veg_type IN ('veg', 'egg', 'nonveg')", name='ck_dishes_veg_type'),
        sa.CheckConstraint('prep_minutes > 0', name='ck_dishes_prep_minutes'),
        sa.CheckConstraint('price > 0', name='ck_dishes_price'),
        sa.CheckConstraint('rating BETWEEN 0 AND 5', name='ck_dishes_rating'),
        sa.CheckConstraint('spice_level BETWEEN 0 AND 5', name='ck_dishes_spice_level'),
        sa.ForeignKeyConstraint(['restaurant_id'], ['restaurants.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_dishes_restaurant_id'), 'dishes', ['restaurant_id'], unique=False)
    op.create_table('orders',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('owner_id', sa.Uuid(), nullable=False),
        sa.Column('restaurant_id', sa.String(), nullable=False),
        sa.Column('total_paise', sa.BigInteger(), nullable=False),
        sa.Column('status', sa.Text(), server_default='PLACED', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')", name='ck_orders_status'),
        sa.CheckConstraint('total_paise >= 0', name='ck_orders_total'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id']),
        sa.ForeignKeyConstraint(['restaurant_id'], ['restaurants.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_orders_owner_created', 'orders', ['owner_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_orders_restaurant_id'), 'orders', ['restaurant_id'], unique=False)
    op.create_table('profiles',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('city', sa.Text(), nullable=False),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('diet', sa.Text(), nullable=False),
        sa.Column('allergens', postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column('budget_paise', sa.BigInteger(), nullable=False),
        sa.CheckConstraint("diet IN ('veg', 'jain', 'eggetarian', 'nonveg')", name='ck_profiles_diet'),
        sa.CheckConstraint('budget_paise >= 0', name='ck_profiles_budget'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id'),
    )
    op.create_table('cart_lines',
        sa.Column('owner_id', sa.Uuid(), nullable=False),
        sa.Column('dish_id', sa.String(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.CheckConstraint('quantity > 0', name='ck_cart_lines_quantity'),
        sa.ForeignKeyConstraint(['dish_id'], ['dishes.id']),
        sa.ForeignKeyConstraint(['owner_id'], ['carts.owner_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('owner_id', 'dish_id'),
    )
    op.create_index(op.f('ix_cart_lines_dish_id'), 'cart_lines', ['dish_id'], unique=False)
    op.create_table('order_lines',
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('dish_id', sa.String(), nullable=False),
        sa.Column('dish_name', sa.Text(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_price_paise', sa.BigInteger(), nullable=False),
        sa.CheckConstraint('quantity > 0', name='ck_order_lines_quantity'),
        sa.CheckConstraint('unit_price_paise > 0', name='ck_order_lines_unit_price'),
        sa.ForeignKeyConstraint(['dish_id'], ['dishes.id']),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('order_id', 'dish_id'),
    )
    op.create_index(op.f('ix_order_lines_dish_id'), 'order_lines', ['dish_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_order_lines_dish_id'), table_name='order_lines')
    op.drop_table('order_lines')
    op.drop_index(op.f('ix_cart_lines_dish_id'), table_name='cart_lines')
    op.drop_table('cart_lines')
    op.drop_table('profiles')
    op.drop_index(op.f('ix_orders_restaurant_id'), table_name='orders')
    op.drop_index('ix_orders_owner_created', table_name='orders')
    op.drop_table('orders')
    op.drop_index(op.f('ix_dishes_restaurant_id'), table_name='dishes')
    op.drop_table('dishes')
    op.drop_table('carts')
    op.drop_index(op.f('ix_auth_sessions_user_id'), table_name='auth_sessions')
    op.drop_index(op.f('ix_auth_sessions_expires_at'), table_name='auth_sessions')
    op.drop_table('auth_sessions')
    op.drop_table('users')
    op.drop_index('ix_restaurants_city_cuisine', table_name='restaurants')
    op.drop_table('restaurants')

#!/usr/bin/env python3
"""
Migration script to add missing columns to orders table.
Run this before starting your FastAPI app if you have existing data.

Usage: python artifacts/api-server/migrate_orders_table.py
"""

import os
from sqlalchemy import text, inspect
from database import engine

def migrate():
    """Add missing columns to orders table if they don't exist."""
    
    # Connect to the database
    with engine.connect() as conn:
        # Get inspector to check existing columns
        inspector = inspect(engine)
        
        if "orders" not in inspector.get_table_names():
            print("❌ 'orders' table does not exist. Run your FastAPI app first to create it.")
            return False
        
        existing_columns = {col['name'] for col in inspector.get_columns('orders')}
        print(f"✓ Found 'orders' table with columns: {existing_columns}")
        
        # Columns to add with their SQL definitions
        columns_to_add = {
            'payment_mode': "VARCHAR(30) NOT NULL DEFAULT 'upi'",
            'paid_at': "TIMESTAMP NULL",
            'refund_amount': "NUMERIC(10, 2) NULL",
            'refund_reason': "VARCHAR(500) NULL",
        }
        
        # Track which columns were added
        added_columns = []
        skipped_columns = []
        
        # Add each column if it doesn't exist
        for col_name, col_def in columns_to_add.items():
            if col_name in existing_columns:
                print(f"  ⊘ Column '{col_name}' already exists, skipping...")
                skipped_columns.append(col_name)
            else:
                try:
                    sql = f"ALTER TABLE orders ADD COLUMN {col_name} {col_def};"
                    print(f"  → Adding column '{col_name}'...")
                    conn.execute(text(sql))
                    conn.commit()
                    added_columns.append(col_name)
                    print(f"    ✓ Added '{col_name}' successfully")
                except Exception as e:
                    print(f"    ❌ Failed to add '{col_name}': {e}")
                    conn.rollback()
                    return False
        
        print("\n" + "="*60)
        if added_columns:
            print(f"✓ Migration complete! Added {len(added_columns)} column(s):")
            for col in added_columns:
                print(f"  • {col}")
        
        if skipped_columns:
            print(f"⊘ Skipped {len(skipped_columns)} column(s) (already exist):")
            for col in skipped_columns:
                print(f"  • {col}")
        
        print("="*60)
        print("\n🎉 Your orders table is now ready!\n")
        return True

if __name__ == "__main__":
    print("🔄 Starting database migration...\n")
    if migrate():
        print("✅ Migration successful! You can now run your FastAPI app.")
    else:
        print("❌ Migration failed. Check the errors above.")

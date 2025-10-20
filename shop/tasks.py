# tasks.py

from datetime import datetime, timedelta
from models import db, Order, Receipt
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def delete_old_records():
    """
    Delete Order and Receipt records older than 5 weeks.
    This function is intended to be called from a CLI command or scheduler.
    """
    expiration_threshold = datetime.utcnow() - timedelta(weeks=5)

    # Fetch records older than threshold
    old_orders = Order.query.filter(Order.date_created < expiration_threshold).all()
    old_receipts = Receipt.query.filter(Receipt.date < expiration_threshold).all()

    count_orders = len(old_orders)
    count_receipts = len(old_receipts)

    # Delete old orders
    for order in old_orders:
        db.session.delete(order)

    # Delete old receipts
    for receipt in old_receipts:
        db.session.delete(receipt)

    # Commit the deletions to the database
    db.session.commit()

    # Log the results
    logger.info(f"[{datetime.utcnow()}] Deleted {count_orders} old orders and {count_receipts} old receipts.")

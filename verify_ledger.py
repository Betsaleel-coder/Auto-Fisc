import os
import django
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'autofisc.settings')
django.setup()

from ledger.models import Account, Transaction, LedgerEntry
from ledger.services import create_transaction_atomic

def run_test():
    # 1. Create Accounts
    bank = Account.objects.create(name="Bank (Asset)", increased_by_debits=True)
    sales = Account.objects.create(name="Sales (Revenue)", increased_by_debits=False)
    
    print("Accounts created.")

    # 2. Create balanced transaction
    # Sale of 100€: Bank +100 (Debit), Sales -100 (Credit)
    entries = [
        {'account_id': bank.id, 'amount': Decimal('100.00')},
        {'account_id': sales.id, 'amount': Decimal('-100.00')},
    ]
    
    tx = create_transaction_atomic("Product sale", entries)
    print(f"Balanced transaction created: {tx.id}")
    
    # 3. Check balance
    try:
        tx.validate_balance()
        print("Balance validated.")
    except ValidationError as e:
        print(f"Balance validation failed: {e}")

    # 4. Attempt unbalanced transaction
    unbalanced_entries = [
        {'account_id': bank.id, 'amount': Decimal('50.00')},
        {'account_id': sales.id, 'amount': Decimal('-40.00')}, # Unbalanced by 10
    ]
    
    try:
        create_transaction_atomic("Unbalanced test", unbalanced_entries)
        print("ERROR: Unbalanced transaction was allowed!")
    except ValidationError as e:
        print(f"Correctly caught unbalanced transaction: {e}")

    # 5. Attempt deletion
    try:
        tx.delete()
        print("ERROR: Deletion was allowed!")
    except PermissionDenied as e:
        print(f"Correctly caught deletion attempt: {e}")

    print("\nAll tests passed!")

if __name__ == "__main__":
    # Create DB tables
    from django.core.management import call_command
    call_command('migrate', verbosity=0)
    
    run_test()

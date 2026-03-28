from decimal import Decimal
from typing import List, Dict
from django.db import transaction
from django.core.exceptions import ValidationError
from .models import Transaction, LedgerEntry, Account

def create_transaction_atomic(description: str, ledger_entries_data: List[Dict]) -> Transaction:
    """
    Creates a transaction and its associated ledger entries atomically.
    
    Args:
        description: A text description of the transaction.
        ledger_entries_data: A list of dictionaries containing 'account_id' and 'amount' (Decimal).
    
    Règle absolue: Ordonner les comptes ciblés par ID ascendant avant d'appliquer select_for_update() pour éviter les deadlocks.
    """
    with transaction.atomic():
        # Extract unique account IDs and sort them to ensure consistent locking order
        account_ids = sorted(list(set(entry['account_id'] for entry in ledger_entries_data)))
        
        # [Règle Concurrence] Lock the target accounts in order
        # select_for_update() locks the rows until the transaction ends.
        Account.objects.select_for_update().filter(id__in=account_ids).order_by('id')
        
        # [Règle Métier] algebraic sum of LedgerEntry must be strictly equal to 0
        total_sum = sum(Decimal(str(e['amount'])) for e in ledger_entries_data)
        if total_sum != Decimal('0'):
            raise ValidationError(f"Transaction sum must be 0 (current: {total_sum})")
            
        # Create the transaction event
        new_transaction = Transaction.objects.create(description=description)
        
        # Create ledger entries
        entries = [
            LedgerEntry(
                transaction=new_transaction,
                account_id=e['account_id'],
                amount=e['amount']
            ) for e in ledger_entries_data
        ]
        
        LedgerEntry.objects.bulk_create(entries)
        
        # Final validation (optional if we already checked sum above, but good for safety)
        # However, bulk_create doesn't trigger signals or clean methods.
        # But our service-level check is the primary guard.
        
        return new_transaction

def void_transaction(transaction_to_void: Transaction, reason: str = None) -> Transaction:
    """
    Reverses a transaction by creating a new one with inverted amounts (Void/Contrepassation).
    """
    if transaction_to_void.is_voided:
        raise ValidationError("Transaction is already voided.")

    with transaction.atomic():
        # Lock accounts in order again
        entries = transaction_to_void.entries.all()
        account_ids = sorted(list(set(e.account_id for e in entries)))
        Account.objects.select_for_update().filter(id__in=account_ids).order_by('id')

        # Create the reversing entries
        void_data = [
            {'account_id': e.account_id, 'amount': -e.amount} 
            for e in entries
        ]
        
        # Description for the voiding transaction
        desc = f"VOID: {transaction_to_void.description}"
        if reason:
            desc += f" | Reason: {reason}"
            
        voiding_tx = create_transaction_atomic(desc, void_data)
        
        # Mark as voided and link
        transaction_to_void.is_voided = True
        transaction_to_void.void_transaction = voiding_tx
        transaction_to_void.save()
        
        return voiding_tx

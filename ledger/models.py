from django.db import models
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum

class Account(models.Model):
    """
    Represents a financial account in the ledger.
    Behavior depends on increased_by_debits (Debit vs Credit accounts).
    """
    name = models.CharField(max_length=255, unique=True)
    increased_by_debits = models.BooleanField(
        help_text="True for assets/expenses (Debit increased), False for liabilities/equity/revenue (Credit increased)."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Transaction(models.Model):
    """
    An immutable event in the system. Represents the parent of LedgerEntries.
    """
    description = models.TextField()
    is_voided = models.BooleanField(default=False)
    void_transaction = models.ForeignKey(
        'self', 
        null=True, 
        blank=True, 
        on_delete=models.PROTECT, 
        related_name='voiding_for',
        help_text="The transaction that reverses this transaction."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Deletions are not allowed in the ledger system for auditability.")

    def validate_balance(self):
        """
        Ensures that the sum of LedgerEntries is zero.
        """
        total = self.entries.aggregate(total=Sum('amount'))['total'] or 0
        if total != 0:
            raise ValidationError(f"Transaction is unbalanced. Total sum of ledger entries must be 0, but is {total}.")

    def __str__(self):
        return f"Transaction {self.pk}: {self.description[:50]}"

class LedgerEntry(models.Model):
    """
    Individual debit/credit entry.
    Debits are stored as positive values, credits as negative values.
    """
    transaction = models.ForeignKey(
        Transaction, 
        on_delete=models.CASCADE, 
        related_name='entries'
    )
    account = models.ForeignKey(
        Account, 
        on_delete=models.PROTECT, 
        related_name='entries'
    )
    amount = models.DecimalField(
        max_digits=19, 
        decimal_places=4,
        help_text="Positive for Debit, Negative for Credit."
    )

    def __str__(self):
        type_str = "DR" if self.amount > 0 else "CR"
        return f"{type_str} | {self.account.name} | {abs(self.amount)}"

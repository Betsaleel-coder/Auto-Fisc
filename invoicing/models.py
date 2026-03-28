from django.db import models, transaction
from decimal import Decimal
from companies.models import CompanyProfile
from tax_engine.models import TaxCategory
from tax_engine.services import TaxCalculator

class Invoice(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('VALIDATED', 'Validated'),
        ('PAID', 'Paid'),
        ('VOID', 'Void'),
    ]
    company = models.ForeignKey(CompanyProfile, on_delete=models.PROTECT)
    client_name = models.CharField(max_length=255)
    issue_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')
    
    total_ht = models.DecimalField(max_digits=19, decimal_places=4, default=Decimal('0.0000'))
    total_tax = models.DecimalField(max_digits=19, decimal_places=4, default=Decimal('0.0000'))
    total_ttc = models.DecimalField(max_digits=19, decimal_places=4, default=Decimal('0.0000'))

    def update_totals(self):
        """
        Calculates and updates the invoice totals based on its lines.
        Ensures atomicity within the parent transaction.
        """
        lines = self.lines.all()
        aggregated_ht = sum((l.line_total_ht for l in lines), Decimal('0.0000'))
        aggregated_tax = sum((l.line_tax_amount for l in lines), Decimal('0.0000'))
        
        self.total_ht = aggregated_ht
        self.total_tax = aggregated_tax
        self.total_ttc = self.total_ht + self.total_tax
        self.save(update_fields=['total_ht', 'total_tax', 'total_ttc'])

    def __str__(self):
        return f"Invoice {self.pk} - {self.client_name} ({self.issue_date})"

class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='lines')
    description = models.TextField()
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    unit_price_ht = models.DecimalField(max_digits=19, decimal_places=4)
    applied_tax_category = models.ForeignKey(TaxCategory, on_delete=models.PROTECT, null=True, blank=True)
    
    line_total_ht = models.DecimalField(max_digits=19, decimal_places=4, editable=False)
    line_tax_amount = models.DecimalField(max_digits=19, decimal_places=4, editable=False)
    line_total_ttc = models.DecimalField(max_digits=19, decimal_places=4, editable=False)

    def save(self, *args, **kwargs):
        """
        Orchestration logic: Calculates line totals and refreshes the parent invoice.
        """
        # 1. Base calculations
        self.line_total_ht = Decimal(str(self.quantity)) * Decimal(str(self.unit_price_ht))
        
        # 2. Tax Calculation Oracle call
        if self.applied_tax_category:
            # Check if category has progressive rules
            is_progressive = self.applied_tax_category.rules.filter(bracket_min__isnull=False).exists()
            
            if is_progressive:
                self.line_tax_amount = TaxCalculator.calculate_progressive_tax(
                    self.line_total_ht, self.applied_tax_category.code, self.invoice.issue_date
                )
            else:
                self.line_tax_amount = TaxCalculator.calculate_tax(
                    self.line_total_ht, self.applied_tax_category.code, self.invoice.issue_date
                )
        else:
            self.line_tax_amount = Decimal('0.0000')

        self.line_total_ttc = self.line_total_ht + self.line_tax_amount
        
        # 3. Persistence and Synchronization
        with transaction.atomic():
            super().save(*args, **kwargs)
            self.invoice.update_totals()

    def delete(self, *args, **kwargs):
        """
        Ensure invoice totals are recalculated upon line deletion.
        """
        invoice = self.invoice
        with transaction.atomic():
            super().delete(*args, **kwargs)
            invoice.update_totals()

    def __str__(self):
        return f"{self.description[:30]} (x{self.quantity})"

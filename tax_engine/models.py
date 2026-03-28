from django.db import models
from django.core.exceptions import ValidationError
from django.db.models import Q

class TaxCategory(models.Model):
    """
    Groups tax rules by category (e.g. 'TVA_NORMALE', 'IRPP').
    """
    code = models.CharField(max_length=50, unique=True, help_text="Unique identifier for the tax type.")
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    def __str__(self):
        return f"{self.name} ({self.code})"

    class Meta:
        verbose_name_plural = "Tax categories"

class TaxRule(models.Model):
    """
    A temporal rule defining the rate for a TaxCategory.
    """
    category = models.ForeignKey(TaxCategory, on_delete=models.CASCADE, related_name='rules')
    rate = models.DecimalField(max_digits=19, decimal_places=4, help_text="Tax rate as a percentage or fixed amount.")
    is_fixed_amount = models.BooleanField(default=False, help_text="True if 'rate' is a fixed fee, False if it's a percentage.")
    
    # Brackets for progressive tax (e.g. IRPP)
    bracket_min = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    bracket_max = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    
    valid_from = models.DateField()
    valid_until = models.DateField(null=True, blank=True, help_text="None means the rule is active indefinitely.")

    def clean(self):
        """
        [Contrainte] Il ne peut pas y avoir de chevauchement de dates pour une même TaxCategory.
        """
        # 1. Date Order Check
        if self.valid_until and self.valid_from > self.valid_until:
            raise ValidationError("valid_from must be earlier than valid_until.")

        # 2. Overlap detection (Date + Brackets)
        qs = TaxRule.objects.filter(category=self.category)
        if self.pk:
            qs = qs.exclude(pk=self.pk)

        # Find rules overlapping in terms of date
        date_overlap_qs = qs.filter(
            Q(valid_until__isnull=True) | Q(valid_until__gte=self.valid_from)
        )
        if self.valid_until:
            date_overlap_qs = date_overlap_qs.filter(valid_from__lte=self.valid_until)

        from decimal import Decimal
        inf = Decimal('Infinity')

        for conflict in date_overlap_qs:
            # Case A: Neither has brackets -> Pure date overlap
            if (self.bracket_min is None and self.bracket_max is None and 
                conflict.bracket_min is None and conflict.bracket_max is None):
                raise ValidationError(f"Date overlap detected with existing rule (ID: {conflict.id}).")
            
            # Case B: Mixed (one has brackets, one doesn't) -> Incompatible
            if (self.bracket_min is None and self.bracket_max is None) or \
               (conflict.bracket_min is None and conflict.bracket_max is None):
                raise ValidationError(f"Cannot mix progressive and non-progressive rules in the same period (Conflict ID: {conflict.id}).")

            # Case C: Both have brackets -> Check for bracket intersection
            s_min = self.bracket_min or Decimal('0')
            s_max = self.bracket_max or inf
            c_min = conflict.bracket_min or Decimal('0')
            c_max = conflict.bracket_max or inf

            if s_min < c_max and c_min < s_max:
                raise ValidationError(
                    f"Bracket overlap detected with rule {conflict.id} "
                    f"[{c_min}, {c_max}] during the same active period."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.category.code}: {self.rate}{'$' if self.is_fixed_amount else '%'} from {self.valid_from}"

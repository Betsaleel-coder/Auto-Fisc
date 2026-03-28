from decimal import Decimal
from datetime import date
from typing import Optional
from django.db.models import Q
from .models import TaxCategory, TaxRule

class TaxCalculator:
    """
    Service class to handle tax calculations and rule lookup.
    """

    @staticmethod
    def get_active_rule(tax_code: str, transaction_date: date) -> Optional[TaxRule]:
        """
        Retrieves the tax rule active for a specific code and date.
        """
        try:
            category = TaxCategory.objects.get(code=tax_code)
            return TaxRule.objects.filter(
                category=category,
                valid_from__lte=transaction_date
            ).filter(
                Q(valid_until__isnull=True) | Q(valid_until__gte=transaction_date)
            ).get()
        except (TaxCategory.DoesNotExist, TaxRule.DoesNotExist):
            return None

    @staticmethod
    def calculate_tax(amount: Decimal, tax_code: str, transaction_date: date) -> Decimal:
        """
        Calculates the tax amount (proportional or fixed).
        """
        rule = TaxCalculator.get_active_rule(tax_code, transaction_date)
        if not rule:
            raise ValueError(f"No active tax rule found for code '{tax_code}' on {transaction_date}")
        
        # Ensure Decimals for calculation
        amount = Decimal(str(amount))
        rate = Decimal(str(rule.rate))

        if rule.is_fixed_amount:
            # Fixed amount (forfait/constante)
            return rate
        else:
            # Percentage calculation (rate is the direct decimal multiplier, e.g. 0.18)
            return amount * rate

    @staticmethod
    def calculate_progressive_tax(base_amount: Decimal, tax_code: str, transaction_date: date) -> Decimal:
        """
        Calculates tax using progressive brackets (tranches).
        Each rule in the category represents a bracket [bracket_min, bracket_max].
        """
        try:
            category = TaxCategory.objects.get(code=tax_code)
        except TaxCategory.DoesNotExist:
            raise ValueError(f"Tax code '{tax_code}' not found.")

        # Get all rules for this category active at the date, sorted by bracket start
        rules = TaxRule.objects.filter(
            category=category,
            valid_from__lte=transaction_date
        ).filter(
            Q(valid_until__isnull=True) | Q(valid_until__gte=transaction_date)
        ).order_by('bracket_min')

        if not rules.exists():
            raise ValueError(f"No active rules found for '{tax_code}' on {transaction_date}")

        total_tax = Decimal('0.0000')
        base_amount = Decimal(str(base_amount))

        for rule in rules:
            b_min = rule.bracket_min or Decimal('0.0000')
            b_max = rule.bracket_max # None means infinity
            
            # If the amount hasn't reached this bracket, we stop (since they are ordered)
            if base_amount <= b_min:
                break
                
            # Calculate the portion of base_amount that falls into this bracket
            upper_limit = min(base_amount, b_max) if b_max is not None else base_amount
            taxable_amount = upper_limit - b_min
            
            if taxable_amount > 0:
                if rule.is_fixed_amount:
                    total_tax += Decimal(str(rule.rate))
                else:
                    total_tax += taxable_amount * Decimal(str(rule.rate))

        return total_tax

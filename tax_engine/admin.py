from django.contrib import admin
from .models import TaxCategory, TaxRule

@admin.register(TaxCategory)
class TaxCategoryAdmin(admin.ModelAdmin):
    list_display = ('code', 'name')
    search_fields = ('code', 'name')

@admin.register(TaxRule)
class TaxRuleAdmin(admin.ModelAdmin):
    list_display = ('category', 'rate', 'is_fixed_amount', 'valid_from', 'valid_until')
    list_filter = ('category', 'is_fixed_amount')
    date_hierarchy = 'valid_from'

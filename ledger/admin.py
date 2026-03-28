from django.contrib import admin
from .models import Account, Transaction, LedgerEntry

@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('name', 'increased_by_debits', 'created_at')
    search_fields = ('name',)

class LedgerEntryInline(admin.TabularInline):
    model = LedgerEntry
    extra = 0

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('id', 'description', 'is_voided', 'created_at')
    list_filter = ('is_voided',)
    search_fields = ('description',)
    inlines = [LedgerEntryInline]
    readonly_fields = ('void_transaction',)

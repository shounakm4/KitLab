# add accepted booking details, equipment requirements, payments and booking history
# this lets confirmation preserve the agreed deal without changing older demo reservations
# django generated these database steps from our models and runs them with migrate
# keep this file in git so every teammate can build the same database structure

import django.core.validators
import django.db.models.deletion
import storefront.models
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0003_unitallocation_booking_unitallocation_unit_and_more'),
        ('storefront', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='BookingEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(default='Confirmed', max_length=20)),
                ('note', models.CharField(max_length=255)),
                ('timestamp', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ['-timestamp', '-pk'],
            },
        ),
        migrations.CreateModel(
            name='BookingLine',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('Base', 'Base'), ('AddOn', 'AddOn')], max_length=5)),
                ('name', models.CharField(max_length=120)),
                ('description', models.TextField(blank=True)),
                ('daily_price', models.DecimalField(decimal_places=2, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
            ],
            options={
                'ordering': ['pk'],
            },
        ),
        migrations.CreateModel(
            name='BookingRequirement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('equipment_name', models.CharField(max_length=120)),
                ('quantity', models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
            ],
            options={
                'ordering': ['pk'],
            },
        ),
        migrations.CreateModel(
            name='Payment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reference', models.CharField(default=storefront.models.payment_reference, max_length=24, unique=True)),
                ('request_key', models.UUIDField(unique=True)),
                ('kind', models.CharField(choices=[('Initial', 'Initial')], default='Initial', max_length=10)),
                ('amount', models.DecimalField(decimal_places=2, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.AddField(
            model_name='booking',
            name='collection_address',
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name='booking',
            name='collection_area',
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name='booking',
            name='commission_rate',
            field=models.DecimalField(decimal_places=4, default=Decimal('0.1000'), max_digits=5, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(1)]),
        ),
        migrations.AddField(
            model_name='booking',
            name='confirmation_key',
            field=models.UUIDField(blank=True, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='booking',
            name='daily_charge',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True),
        ),
        migrations.AddField(
            model_name='booking',
            name='package_category',
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name='booking',
            name='package_title',
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name='booking',
            name='rental_terms',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='booking',
            name='shop_name',
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name='booking',
            name='total',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True),
        ),
        migrations.AddConstraint(
            model_name='booking',
            constraint=models.CheckConstraint(condition=models.Q(('total__isnull', True), ('total__gt', 0), _connector='OR'), name='storefront_booking_positive_total'),
        ),
        migrations.AddConstraint(
            model_name='booking',
            constraint=models.CheckConstraint(condition=models.Q(('commission_rate__gte', 0), ('commission_rate__lte', 1)), name='storefront_booking_commission_range'),
        ),
        migrations.AddField(
            model_name='bookingevent',
            name='booking',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='events', to='storefront.booking'),
        ),
        migrations.AddField(
            model_name='bookingevent',
            name='performed_by',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='bookingline',
            name='addon',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.RESTRICT, to='inventory.addon'),
        ),
        migrations.AddField(
            model_name='bookingline',
            name='booking',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='lines', to='storefront.booking'),
        ),
        migrations.AddField(
            model_name='bookingline',
            name='package',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.RESTRICT, to='inventory.package'),
        ),
        migrations.AddField(
            model_name='bookingrequirement',
            name='equipment_type',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, to='inventory.equipmenttype'),
        ),
        migrations.AddField(
            model_name='bookingrequirement',
            name='line',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='requirements', to='storefront.bookingline'),
        ),
        migrations.AddField(
            model_name='payment',
            name='booking',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='payments', to='storefront.booking'),
        ),
        migrations.AddConstraint(
            model_name='bookingline',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('addon__isnull', True), ('kind', 'Base'), ('package__isnull', False)), models.Q(('addon__isnull', False), ('kind', 'AddOn'), ('package__isnull', True)), _connector='OR'), name='storefront_line_source'),
        ),
        migrations.AddConstraint(
            model_name='bookingline',
            constraint=models.UniqueConstraint(condition=models.Q(('kind', 'Base')), fields=('booking',), name='storefront_one_base_line'),
        ),
        migrations.AddConstraint(
            model_name='bookingline',
            constraint=models.UniqueConstraint(fields=('booking', 'addon'), name='storefront_unique_booking_addon'),
        ),
        migrations.AddConstraint(
            model_name='bookingline',
            constraint=models.CheckConstraint(condition=models.Q(('daily_price__gt', 0)), name='storefront_line_positive_price'),
        ),
        migrations.AddConstraint(
            model_name='bookingrequirement',
            constraint=models.UniqueConstraint(fields=('line', 'equipment_type'), name='storefront_unique_line_requirement'),
        ),
        migrations.AddConstraint(
            model_name='bookingrequirement',
            constraint=models.CheckConstraint(condition=models.Q(('quantity__gt', 0)), name='storefront_requirement_positive_quantity'),
        ),
        migrations.AddConstraint(
            model_name='payment',
            constraint=models.UniqueConstraint(condition=models.Q(('kind', 'Initial')), fields=('booking',), name='storefront_one_initial_payment'),
        ),
        migrations.AddConstraint(
            model_name='payment',
            constraint=models.CheckConstraint(condition=models.Q(('amount__gt', 0)), name='storefront_payment_positive_amount'),
        ),
    ]

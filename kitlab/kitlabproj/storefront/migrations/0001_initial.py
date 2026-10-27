# create the booking table with its customer, shop, kit, dates and status
# availability needs these saved reservations to check future rental dates
# django generated these database steps from our models and runs them with migrate
# keep this file in git so every teammate can build the same database structure

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('inventory', '0002_unitallocation_addon_package_packageaddon_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Booking',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reference', models.CharField(max_length=40, unique=True)),
                ('start_date', models.DateField()),
                ('end_date', models.DateField()),
                ('status', models.CharField(choices=[('Confirmed', 'Confirmed'), ('Collected', 'Collected'), ('Completed', 'Completed'), ('Cancelled', 'Cancelled')], default='Confirmed', max_length=10)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('customer', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='bookings', to=settings.AUTH_USER_MODEL)),
                ('package', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='bookings', to='inventory.package')),
                ('shop', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='bookings', to='inventory.shop')),
            ],
            options={
                'constraints': [models.CheckConstraint(condition=models.Q(('end_date__gte', models.F('start_date'))), name='storefront_booking_date_order')],
            },
        ),
    ]

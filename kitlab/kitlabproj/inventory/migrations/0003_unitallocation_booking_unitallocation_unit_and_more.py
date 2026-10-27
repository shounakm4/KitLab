# link each allocation to its booking and exact physical equipment unit
# add database rules for positive values, unique pairs and valid date order
# django generated these database steps from our models and runs them with migrate
# keep this file in git so every teammate can build the same database structure

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0002_unitallocation_addon_package_packageaddon_and_more'),
        ('storefront', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='unitallocation',
            name='booking',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='allocations', to='storefront.booking'),
        ),
        migrations.AddField(
            model_name='unitallocation',
            name='unit',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='allocations', to='inventory.equipmentunit'),
        ),
        migrations.AddConstraint(
            model_name='addon',
            constraint=models.CheckConstraint(condition=models.Q(('quantity__gt', 0)), name='inventory_addon_positive_quantity'),
        ),
        migrations.AddConstraint(
            model_name='addon',
            constraint=models.CheckConstraint(condition=models.Q(('price__gt', 0)), name='inventory_addon_positive_price'),
        ),
        migrations.AddConstraint(
            model_name='packageaddon',
            constraint=models.UniqueConstraint(fields=('package', 'addon'), name='inventory_unique_package_addon'),
        ),
        migrations.AddConstraint(
            model_name='package',
            constraint=models.CheckConstraint(condition=models.Q(('price__gt', 0)), name='inventory_package_positive_price'),
        ),
        migrations.AddConstraint(
            model_name='packagecomponent',
            constraint=models.UniqueConstraint(fields=('package', 'equipment_type'), name='inventory_unique_package_type'),
        ),
        migrations.AddConstraint(
            model_name='packagecomponent',
            constraint=models.CheckConstraint(condition=models.Q(('quantity__gt', 0)), name='inventory_component_positive_quantity'),
        ),
        migrations.AddConstraint(
            model_name='unitallocation',
            constraint=models.UniqueConstraint(fields=('booking', 'unit'), name='inventory_unique_booking_unit'),
        ),
        migrations.AddConstraint(
            model_name='unitallocation',
            constraint=models.CheckConstraint(condition=models.Q(('end_date__gte', models.F('start_date'))), name='inventory_allocation_date_order'),
        ),
    ]

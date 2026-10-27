# create the kit, component, add-on and allowed-extra tables
# also start the allocation table so bookings can link to real equipment later
# django generated these database steps from our models and runs them with migrate
# keep this file in git so every teammate can build the same database structure

import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='UnitAllocation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('start_date', models.DateField()),
                ('end_date', models.DateField()),
            ],
        ),
        migrations.CreateModel(
            name='AddOn',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=120)),
                ('description', models.TextField(blank=True, max_length=1000)),
                ('quantity', models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ('price', models.DecimalField(decimal_places=2, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('is_active', models.BooleanField(default=True)),
                ('equipment_type', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='addons', to='inventory.equipmenttype')),
                ('shop', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='addons', to='inventory.shop')),
            ],
            options={
                'ordering': ['name', 'pk'],
            },
        ),
        migrations.CreateModel(
            name='Package',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=120)),
                ('category', models.CharField(max_length=80)),
                ('description', models.TextField(max_length=2000)),
                ('price', models.DecimalField(decimal_places=2, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('is_published', models.BooleanField(default=False)),
                ('shop', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='packages', to='inventory.shop')),
            ],
            options={
                'ordering': ['title', 'pk'],
            },
        ),
        migrations.CreateModel(
            name='PackageAddOn',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('addon', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='package_links', to='inventory.addon')),
                ('package', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='addon_links', to='inventory.package')),
            ],
        ),
        migrations.AddField(
            model_name='package',
            name='addons',
            field=models.ManyToManyField(related_name='packages', through='inventory.PackageAddOn', to='inventory.addon'),
        ),
        migrations.CreateModel(
            name='PackageComponent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('quantity', models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ('equipment_type', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='package_components', to='inventory.equipmenttype')),
                ('package', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='components', to='inventory.package')),
            ],
            options={
                'ordering': ['pk'],
            },
        ),
    ]

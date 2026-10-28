# keep the original charge and add separate extension/payment records
# copy existing purchases' current terms before any extensions can change their return dates
# django runs these steps with migrate so teammates share the same database structure
import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


def preserve_original_deal(apps, schema_editor):
    # existing purchases have not had extensions yet, so their current deal is the original
    booking = apps.get_model('storefront', 'Booking')
    booking.objects.using(schema_editor.connection.alias).filter(confirmation_key__isnull=False).update(
        initial_end_date=models.F('end_date'), initial_total=models.F('total'))


class Migration(migrations.Migration):

    dependencies = [
        ('storefront', '0003_booking_cancelled_at_refund'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='booking',
            name='initial_end_date',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='booking',
            name='initial_total',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True),
        ),
        migrations.RunPython(preserve_original_deal, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='payment',
            name='kind',
            field=models.CharField(choices=[('Initial', 'Initial'), ('Extension', 'Extension')], default='Initial', max_length=10),
        ),
        migrations.CreateModel(
            name='RentalExtension',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('request_key', models.UUIDField(unique=True)),
                ('previous_end_date', models.DateField()),
                ('new_end_date', models.DateField()),
                ('extra_days', models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ('daily_charge', models.DecimalField(decimal_places=2, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('charge', models.DecimalField(decimal_places=2, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('commission_rate', models.DecimalField(decimal_places=4, max_digits=5, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(1)])),
                ('cutoff_at', models.DateTimeField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('booking', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='extensions', to='storefront.booking')),
                ('performed_by', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['pk'],
            },
        ),
        migrations.AddField(
            model_name='payment',
            name='extension',
            field=models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.RESTRICT, related_name='payment', to='storefront.rentalextension'),
        ),
        migrations.AddConstraint(
            model_name='payment',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('extension__isnull', True), ('kind', 'Initial')), models.Q(('extension__isnull', False), ('kind', 'Extension')), _connector='OR'), name='storefront_payment_source'),
        ),
        migrations.AddConstraint(
            model_name='rentalextension',
            constraint=models.UniqueConstraint(fields=('booking', 'new_end_date'), name='storefront_unique_extension_end'),
        ),
        migrations.AddConstraint(
            model_name='rentalextension',
            constraint=models.CheckConstraint(condition=models.Q(('new_end_date__gt', models.F('previous_end_date'))), name='storefront_extension_date_order'),
        ),
        migrations.AddConstraint(
            model_name='rentalextension',
            constraint=models.CheckConstraint(condition=models.Q(('charge__gt', 0), ('extra_days__gt', 0)), name='storefront_extension_positive_charge'),
        ),
    ]

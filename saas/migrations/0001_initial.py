import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        migrations.swappable_dependency(settings.OAUTH2_PROVIDER_APPLICATION_MODEL),
        migrations.swappable_dependency(settings.OAUTH2_PROVIDER_GRANT_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Inquiry',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('email', models.EmailField(max_length=254)),
                ('domain', models.CharField(blank=True, max_length=253)),
                ('kind', models.CharField(max_length=16)),
                ('message', models.TextField(max_length=2500)),
                ('created', models.DateTimeField(default=django.utils.timezone.now)),
                ('closed', models.BooleanField(default=False)),
            ],
        ),
        migrations.CreateModel(
            name='Organization',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=100)),
            ],
        ),
        migrations.CreateModel(
            name='Switch',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=64, unique=True)),
                ('enabled', models.BooleanField(default=False)),
            ],
            options={
                'permissions': [('operate', 'Manage the service')],
            },
        ),
        migrations.CreateModel(
            name='Membership',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role', models.CharField(max_length=16)),
                ('private', models.JSONField(default=dict)),
                ('digest', models.CharField(default='off', max_length=8)),
                ('language', models.CharField(default='en', max_length=2)),
                ('alerts', models.BooleanField(default=False)),
                ('generation', models.UUIDField(default=uuid.uuid4)),
                ('unsubscribe', models.UUIDField(default=uuid.uuid4, unique=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name='Connection',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('family', models.UUIDField(unique=True)),
                ('scope', models.CharField(max_length=32)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('application', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.OAUTH2_PROVIDER_APPLICATION_MODEL)),
                ('membership', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.membership')),
            ],
        ),
        migrations.CreateModel(
            name='Monitor',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('provider', models.CharField(max_length=32)),
                ('target', models.CharField(max_length=180)),
                ('interval', models.PositiveIntegerField(default=24)),
                ('generation', models.UUIDField(default=uuid.uuid4)),
                ('paused', models.BooleanField(default=False)),
                ('due', models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ('last_success', models.DateTimeField(null=True)),
                ('lease_end', models.DateTimeField(null=True)),
                ('lease', models.UUIDField(null=True)),
                ('failures', models.PositiveIntegerField(default=0)),
                ('approver', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.membership')),
            ],
        ),
        migrations.CreateModel(
            name='OperatorAction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(max_length=24)),
                ('target', models.CharField(max_length=80)),
                ('before', models.CharField(max_length=100)),
                ('after', models.CharField(max_length=100)),
                ('reason', models.CharField(max_length=240)),
                ('created', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('actor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name='PendingConsent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('grant', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.OAUTH2_PROVIDER_GRANT_MODEL)),
                ('membership', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.membership')),
            ],
        ),
        migrations.CreateModel(
            name='ServiceCost',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('month', models.DateField()),
                ('category', models.CharField(max_length=24)),
                ('usd_minor', models.PositiveBigIntegerField()),
                ('updated', models.DateTimeField(auto_now=True)),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('month', 'category'), name='fs_monthly_cost')],
            },
        ),
        migrations.CreateModel(
            name='Trial',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('started', models.DateTimeField(default=django.utils.timezone.now)),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name='Workspace',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=100)),
                ('domain', models.CharField(max_length=253)),
                ('kind', models.CharField(default='personal', max_length=12)),
                ('created', models.DateTimeField(default=django.utils.timezone.now)),
                ('plan', models.CharField(default='starter', max_length=16)),
                ('state', models.CharField(default='trial', max_length=16)),
                ('until', models.DateTimeField()),
                ('grace', models.DateTimeField(null=True)),
                ('revision', models.PositiveBigIntegerField(default=1)),
                ('brand_data', models.JSONField(default=dict)),
                ('organization', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='saas.organization')),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name='Scan',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('acquired', models.DateTimeField(default=django.utils.timezone.now)),
                ('outcome', models.CharField(max_length=16)),
                ('created_count', models.PositiveIntegerField(default=0)),
                ('monitor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.monitor')),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace')),
            ],
            options={
                'abstract': False,
            },
        ),
        migrations.AddField(
            model_name='monitor',
            name='workspace',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace'),
        ),
        migrations.AddField(
            model_name='membership',
            name='workspace',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace'),
        ),
        migrations.CreateModel(
            name='Invoice',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('provider', models.CharField(max_length=12)),
                ('external_id', models.CharField(max_length=200)),
                ('status', models.CharField(max_length=8)),
                ('amount_minor', models.PositiveBigIntegerField()),
                ('currency', models.CharField(max_length=3)),
                ('occurred_at', models.DateTimeField()),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='saas.workspace')),
            ],
        ),
        migrations.CreateModel(
            name='Invitation',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                ('email', models.EmailField(max_length=254)),
                ('role', models.CharField(max_length=16)),
                ('expires', models.DateTimeField()),
                ('sender', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.membership')),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace')),
            ],
        ),
        migrations.CreateModel(
            name='Delivery',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('generation', models.UUIDField()),
                ('kind', models.CharField(max_length=32)),
                ('slot', models.CharField(max_length=100)),
                ('state', models.CharField(default='pending', max_length=16)),
                ('created', models.DateTimeField(default=django.utils.timezone.now)),
                ('sent', models.DateTimeField(null=True)),
                ('language', models.CharField(default='en', max_length=2)),
                ('recipient', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.membership')),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace')),
            ],
        ),
        migrations.CreateModel(
            name='BillingAccount',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('provider', models.CharField(max_length=12)),
                ('customer', models.CharField(max_length=200, null=True)),
                ('subscription', models.CharField(max_length=200, null=True)),
                ('interval', models.CharField(blank=True, max_length=12)),
                ('checkout_id', models.CharField(max_length=200, null=True)),
                ('pending_price', models.CharField(blank=True, max_length=200)),
                ('synced_at', models.DateTimeField(null=True)),
                ('workspace', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='billing', to='saas.workspace')),
            ],
        ),
        migrations.CreateModel(
            name='Audit',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(max_length=100)),
                ('time', models.DateTimeField(default=django.utils.timezone.now)),
                ('actor', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace')),
            ],
            options={
                'abstract': False,
            },
        ),
        migrations.CreateModel(
            name='BillingEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('provider', models.CharField(max_length=12)),
                ('external_id', models.CharField(max_length=200)),
                ('kind', models.CharField(max_length=90)),
                ('digest', models.CharField(max_length=64)),
                ('occurred_at', models.DateTimeField()),
                ('received_at', models.DateTimeField(auto_now_add=True)),
                ('account', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='saas.billingaccount')),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('provider', 'external_id'), name='fs_bill_delivery')],
            },
        ),
        migrations.CreateModel(
            name='Snapshot',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('acquired', models.DateTimeField(default=django.utils.timezone.now)),
                ('expires', models.DateTimeField(db_index=True)),
                ('day', models.DateField()),
                ('value', models.PositiveBigIntegerField()),
                ('url', models.URLField(max_length=2048)),
                ('ref', models.CharField(max_length=64)),
                ('monitor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.monitor')),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace')),
            ],
            options={
                'unique_together': {('monitor', 'day')},
            },
        ),
        migrations.CreateModel(
            name='Receipt',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key', models.CharField(max_length=100)),
                ('fingerprint', models.CharField(max_length=64)),
                ('operation', models.CharField(max_length=80)),
                ('surface', models.CharField(max_length=16)),
                ('meters', models.JSONField()),
                ('reserved', models.DateTimeField(default=django.utils.timezone.now)),
                ('lease', models.UUIDField(default=uuid.uuid4)),
                ('settled', models.BooleanField(default=False)),
                ('actor', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to='saas.membership')),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace')),
            ],
            options={
                'indexes': [models.Index(fields=['workspace', 'reserved'], name='period_usage')],
                'unique_together': {('workspace', 'key')},
            },
        ),
        migrations.CreateModel(
            name='Observation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ref', models.CharField(max_length=66)),
                ('item', models.CharField(max_length=66)),
                ('facts', models.CharField(max_length=64)),
                ('observed', models.DateTimeField()),
                ('acquired', models.DateTimeField(default=django.utils.timezone.now)),
                ('expires', models.DateTimeField(db_index=True)),
                ('seq', models.PositiveBigIntegerField()),
                ('event', models.JSONField()),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='saas.workspace')),
            ],
            options={
                'unique_together': {('workspace', 'item', 'observed'), ('workspace', 'ref')},
            },
        ),
        migrations.AlterUniqueTogether(
            name='monitor',
            unique_together={('workspace', 'provider', 'target')},
        ),
        migrations.AddConstraint(
            model_name='membership',
            constraint=models.UniqueConstraint(condition=models.Q(('role', 'owner')), fields=('workspace',), name='one_designated_owner'),
        ),
        migrations.AlterUniqueTogether(
            name='membership',
            unique_together={('workspace', 'user')},
        ),
        migrations.AddConstraint(
            model_name='invoice',
            constraint=models.UniqueConstraint(fields=('provider', 'external_id'), name='fs_bill_invoice'),
        ),
        migrations.AlterUniqueTogether(
            name='invitation',
            unique_together={('workspace', 'email')},
        ),
        migrations.AlterUniqueTogether(
            name='delivery',
            unique_together={('recipient', 'kind', 'slot')},
        ),
        migrations.AddConstraint(
            model_name='billingaccount',
            constraint=models.UniqueConstraint(fields=('provider', 'customer'), name='fs_bill_customer'),
        ),
        migrations.AddConstraint(
            model_name='billingaccount',
            constraint=models.UniqueConstraint(fields=('provider', 'subscription'), name='fs_bill_subscription'),
        ),
        migrations.AddConstraint(
            model_name='billingaccount',
            constraint=models.UniqueConstraint(fields=('provider', 'checkout_id'), name='fs_bill_checkout_id'),
        ),
    ]

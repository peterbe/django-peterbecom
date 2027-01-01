import time

from django.contrib.postgres.search import SearchVector
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from peterbecom.chiveproxy.models import Card, Picture


class Command(BaseCommand):
    help = (
        "Set the search vectors on cards and pictures that don't have them yet. "
        "Each batch is committed on its own, so it's safe to stop and run again."
    )

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=500)
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only count the rows that need updating",
        )

    def handle(self, **options):
        batch_size = options["batch_size"]
        if batch_size < 1:
            raise CommandError("--batch-size must be at least 1")
        dry_run = options["dry_run"]

        self._backfill(
            "cards",
            Card.objects.filter(text_search_vector__isnull=True),
            {"text_search_vector": SearchVector("text", config="english")},
            batch_size,
            dry_run,
        )
        self._backfill(
            "pictures",
            Picture.objects.filter(
                Q(caption_search_vector__isnull=True)
                | Q(transcript_search_vector__isnull=True)
            ),
            {
                "caption_search_vector": SearchVector("caption", config="english"),
                "transcript_search_vector": SearchVector(
                    "transcript", config="english"
                ),
            },
            batch_size,
            dry_run,
        )

    def _backfill(self, label, missing, values, batch_size, dry_run):
        total = missing.count()
        if dry_run:
            self.stdout.write(f"{total:,} {label} need updating (dry run)")
            return

        t0 = time.time()
        count = 0
        last_pk = 0
        while True:
            pks = list(
                missing.filter(pk__gt=last_pk)
                .order_by("pk")
                .values_list("pk", flat=True)[:batch_size]
            )
            if not pks:
                break
            # `.update()` leaves `modified` alone and doesn't send signals
            count += missing.model.objects.filter(pk__in=pks).update(**values)
            last_pk = pks[-1]
            self.stdout.write(f"{count:,} of {total:,} {label}")

        took = time.time() - t0
        self.stdout.write(
            self.style.SUCCESS(f"DONE Updated {count:,} {label} in {took:.1f} seconds")
        )

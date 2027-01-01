from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class Card(models.Model):
    url = models.URLField(max_length=400, db_index=True)
    text = models.CharField(max_length=200, default="")
    text_search_vector = SearchVectorField(null=True, blank=True)
    data = models.JSONField(default=dict)
    created = models.DateTimeField(auto_now_add=True)
    modified = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [  # noqa: RUF012
            GinIndex(fields=["text_search_vector"]),
        ]

    def get_text(self, default=""):
        return self.data.get("text") or default

    def __str__(self):
        return self.url


class Picture(models.Model):
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name="pictures")
    order_index = models.PositiveIntegerField(default=0)
    img = models.URLField(max_length=400)
    gifsrc = models.URLField(max_length=400, null=True, blank=True)
    mp4src = models.URLField(max_length=400, null=True, blank=True)
    caption = models.TextField(default="")
    caption_search_vector = SearchVectorField(null=True, blank=True)
    caption_html = models.TextField(default="")
    transcription = models.TextField(default="")
    image_proxy_conversions = models.JSONField(default=dict)
    transcript = models.TextField(null=True, blank=True)
    transcript_search_vector = SearchVectorField(null=True, blank=True)
    transcript_error = models.TextField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    modified = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [  # noqa: RUF012
            GinIndex(fields=["caption_search_vector"]),
            GinIndex(fields=["transcript_search_vector"]),
        ]


class BannedUrlPattern(models.Model):
    pattern = models.CharField(max_length=400)
    is_regex = models.BooleanField(default=False)
    case_insensitive = models.BooleanField(default=False)
    kills = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    modified = models.DateTimeField(auto_now=True)


# These use `.update()`, which doesn't send signals, so they don't recurse.
@receiver(post_save, sender=Card)
def update_card_search_vector(sender, instance, **kwargs):
    Card.objects.filter(pk=instance.pk).update(
        text_search_vector=SearchVector("text", config="english"),
    )


@receiver(post_save, sender=Picture)
def update_picture_search_vectors(sender, instance, **kwargs):
    Picture.objects.filter(pk=instance.pk).update(
        caption_search_vector=SearchVector("caption", config="english"),
        transcript_search_vector=SearchVector("transcript", config="english"),
    )

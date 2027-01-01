from io import StringIO

import pytest
from django.contrib.postgres.search import SearchQuery
from django.core.management import call_command

from peterbecom.chiveproxy.models import Card, Picture


def _matches(model, field, query):
    return model.objects.filter(**{field: SearchQuery(query, config="english")}).count()


@pytest.mark.django_db
def test_card_search_vector_updated_on_save():
    card = Card.objects.create(url="http://example.com", text="Running dogs")
    assert _matches(Card, "text_search_vector", "dog") == 1

    card.text = "Sleeping cats"
    card.save()
    assert _matches(Card, "text_search_vector", "dog") == 0
    assert _matches(Card, "text_search_vector", "cat") == 1


@pytest.mark.django_db
def test_picture_search_vectors_updated_on_save():
    card = Card.objects.create(url="http://example.com", text="Example")
    picture = Picture.objects.create(
        card=card, img="http://example.com/image.jpg", caption="Running dogs"
    )
    other = Picture.objects.create(
        card=card, img="http://example.com/other.jpg", caption="Something else"
    )
    assert _matches(Picture, "caption_search_vector", "dog") == 1
    # No transcript yet
    assert _matches(Picture, "transcript_search_vector", "cat") == 0

    picture.transcript = "Sleeping cats"
    picture.save()
    assert _matches(Picture, "caption_search_vector", "dog") == 1
    assert _matches(Picture, "transcript_search_vector", "cat") == 1

    # Saving one picture leaves the others alone
    other.refresh_from_db()
    assert "someth" in other.caption_search_vector


@pytest.mark.django_db
def test_backfill_search_vectors():
    card = Card.objects.create(url="http://example.com", text="Running dogs")
    # bulk_create doesn't send post_save, so these have no search vectors
    Picture.objects.bulk_create(
        Picture(
            card=card,
            img=f"http://example.com/{i}.jpg",
            caption="Sleeping cats",
            transcript="Flying birds" if i == 0 else None,
        )
        for i in range(5)
    )
    Card.objects.update(text_search_vector=None)
    modified = set(Picture.objects.values_list("id", "modified"))

    out = StringIO()
    call_command("backfill-search-vectors", dry_run=True, stdout=out)
    assert "1 cards need updating" in out.getvalue()
    assert "5 pictures need updating" in out.getvalue()
    assert Picture.objects.filter(caption_search_vector__isnull=True).count() == 5

    out = StringIO()
    call_command("backfill-search-vectors", batch_size=2, stdout=out)
    assert "Updated 1 cards" in out.getvalue()
    assert "Updated 5 pictures" in out.getvalue()
    assert _matches(Card, "text_search_vector", "dog") == 1
    assert _matches(Picture, "caption_search_vector", "cat") == 5
    assert _matches(Picture, "transcript_search_vector", "bird") == 1
    assert set(Picture.objects.values_list("id", "modified")) == modified

    # Nothing left to do, including for pictures without a transcript
    out = StringIO()
    call_command("backfill-search-vectors", stdout=out)
    assert "Updated 0 cards" in out.getvalue()
    assert "Updated 0 pictures" in out.getvalue()

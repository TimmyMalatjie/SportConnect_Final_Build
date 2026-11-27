from django.contrib.auth import get_user_model
from django.test import TestCase

from discovery.forms import FeedPreferenceForm, SavedSearchForm, SearchForm
from discovery.models import FeedPreference, SavedSearch
from locations.models import City, Province, Suburb
from taxonomy.models import Interest, Sport

User = get_user_model()


def make_suburb(name="Centurion"):
    province, _ = Province.objects.get_or_create(name="Gauteng")
    city, _ = City.objects.get_or_create(name="Pretoria", province=province)
    suburb, _ = Suburb.objects.get_or_create(name=name, city=city)
    return suburb


class SearchFormLookupTests(TestCase):
    def setUp(self):
        self.sport, _ = Sport.objects.get_or_create(name="Zorbing")
        self.interest, _ = Interest.objects.get_or_create(
            name="Quidditch", defaults={"category": "special_interest"}
        )
        self.suburb = make_suburb()

    def test_sport_location_are_model_choice_fields(self):
        form = SearchForm()
        self.assertIsInstance(form.fields["sport"], type(form.fields["interest"]))
        self.assertTrue(hasattr(form.fields["location"], "queryset"))

    def test_valid_model_pks_accepted(self):
        form = SearchForm(
            {"q": "run", "sport": self.sport.pk, "location": self.suburb.pk}
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["sport"], self.sport)
        self.assertEqual(form.cleaned_data["location"], self.suburb)

    def test_unknown_pk_rejected(self):
        form = SearchForm({"q": "run", "sport": 999999, "location": 999999})
        self.assertFalse(form.is_valid())
        self.assertIn("sport", form.errors)
        self.assertIn("location", form.errors)

    def test_free_text_sport_rejected(self):
        form = SearchForm({"q": "run", "sport": "Running"})
        self.assertFalse(form.is_valid())
        self.assertIn("sport", form.errors)


class SavedSearchFormTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="searcher", password="pw")
        self.sport, _ = Sport.objects.get_or_create(name="Plogging")
        self.interest, _ = Interest.objects.get_or_create(
            name="Forest bathing", defaults={"category": "special_interest"}
        )
        self.suburb = make_suburb("Hatfield")

    def test_filters_store_model_pks(self):
        saved_search = SavedSearch.objects.create(
            user=self.user, name="commute rides", query="commute"
        )
        form = SavedSearchForm(
            {
                "name": "commute rides",
                "query": "commute",
                "sport": self.sport.pk,
                "interest": self.interest.pk,
                "location": self.suburb.pk,
            },
            instance=saved_search,
        )
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        self.assertEqual(saved.filters["sport"], self.sport.pk)
        self.assertEqual(saved.filters["interest"], self.interest.pk)
        self.assertEqual(saved.filters["location"], self.suburb.pk)


class FeedPreferenceFormTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="reader", password="pw")
        self.interest, _ = Interest.objects.get_or_create(
            name="Macro counting", defaults={"category": "dietary_preference"}
        )

    def test_followed_topics_store_interest_names(self):
        pref = FeedPreference.objects.create(user=self.user)
        form = FeedPreferenceForm(
            {
                "followed_topics": [self.interest.pk],
                "interests_weight": 50,
                "following_weight": 30,
                "recency_weight": 20,
            },
            instance=pref,
        )
        self.assertTrue(form.is_valid(), form.errors)
        pref = form.save()
        self.assertEqual(pref.followed_topics, ["Macro counting"])

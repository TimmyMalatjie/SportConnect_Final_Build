from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from education.models import Collection


User = get_user_model()


class CollectionCrudViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="collection_owner", password="pw")
        self.other_user = User.objects.create_user(username="collection_other", password="pw")
        self.collection = Collection.objects.create(
            owner=self.owner,
            name="Training resources",
            description="Useful articles",
            visibility="private",
        )

    def test_owner_can_create_update_and_delete_collection(self):
        self.client.force_login(self.owner)
        create_response = self.client.post(
            reverse("education:collection_create"),
            {
                "name": "Race preparation",
                "description": "Race-day reading",
                "visibility": "private",
            },
        )
        self.assertRedirects(
            create_response,
            reverse(
                "education:collection_detail",
                kwargs={"pk": Collection.objects.get(name="Race preparation").pk},
            ),
        )
        created = Collection.objects.get(name="Race preparation")

        update_response = self.client.post(
            reverse("education:collection_update", kwargs={"pk": created.pk}),
            {
                "name": "Race preparation updated",
                "description": "Updated reading list",
                "visibility": "private",
            },
        )
        self.assertRedirects(
            update_response,
            reverse("education:collection_detail", kwargs={"pk": created.pk}),
        )
        created.refresh_from_db()
        self.assertEqual(created.name, "Race preparation updated")

        delete_url = reverse("education:collection_delete", kwargs={"pk": created.pk})
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        delete_response = self.client.post(delete_url)
        self.assertRedirects(delete_response, reverse("education:collection_list"))
        self.assertFalse(Collection.objects.filter(pk=created.pk).exists())

    def test_collection_list_uses_dashboard_and_limits_to_owner(self):
        Collection.objects.create(owner=self.other_user, name="Other private list")
        self.client.force_login(self.owner)

        response = self.client.get(reverse("education:collection_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.collection.name)
        self.assertNotContains(response, "Other private list")
        self.assertTemplateUsed(response, "layouts/dashboard.html")

    def test_other_user_cannot_edit_or_delete_collection(self):
        self.client.force_login(self.other_user)

        edit_response = self.client.get(
            reverse("education:collection_update", kwargs={"pk": self.collection.pk})
        )
        delete_response = self.client.post(
            reverse("education:collection_delete", kwargs={"pk": self.collection.pk})
        )

        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(Collection.objects.filter(pk=self.collection.pk).exists())

import django_filters

from .models import CoachingRelationship


class CoachingRelationshipFilterSet(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=CoachingRelationship.Status.choices)
    focus = django_filters.ChoiceFilter(choices=CoachingRelationship.Focus.choices)

    class Meta:
        model = CoachingRelationship
        fields = ["status", "focus"]

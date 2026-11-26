import django_filters

from .models import WorkoutSession


class WorkoutSessionFilterSet(django_filters.FilterSet):
    finished = django_filters.BooleanFilter(method="filter_finished")
    started_after = django_filters.DateFilter(
        field_name="started_at", lookup_expr="date__gte"
    )
    started_before = django_filters.DateFilter(
        field_name="started_at", lookup_expr="date__lte"
    )

    class Meta:
        model = WorkoutSession
        fields = ["finished", "started_after", "started_before"]

    @staticmethod
    def filter_finished(queryset, name, value):
        if value:
            return queryset.filter(ended_at__isnull=False)
        return queryset.filter(ended_at__isnull=True)

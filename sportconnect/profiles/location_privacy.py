def mark_profile_location_visibility(profiles, viewer):
    profiles = list(profiles)
    if not profiles:
        return profiles

    from connections.models import Connection
    from privacy.models import PrivacySetting

    profile_user_ids = [profile.user_id for profile in profiles]
    settings_by_user = PrivacySetting.objects.filter(
        user_id__in=profile_user_ids
    ).in_bulk(field_name="user_id")
    connected_user_ids = set()
    if viewer.is_authenticated:
        connected_user_ids.update(
            Connection.objects.filter(
                user=viewer, partner_id__in=profile_user_ids
            ).values_list("partner_id", flat=True)
        )
        connected_user_ids.update(
            Connection.objects.filter(
                partner=viewer, user_id__in=profile_user_ids
            ).values_list("user_id", flat=True)
        )

    for profile in profiles:
        setting = settings_by_user.get(profile.user_id)
        if viewer.is_authenticated and viewer.pk == profile.user_id:
            profile.show_location = True
            continue
        if not setting:
            profile.show_location = False
            continue

        location_visibility = (
            setting.content_visibility_categories or {}
        ).get("location", "private")
        hidden_sections = setting.hidden_profile_sections or []
        can_show_publicly = (
            setting.visibility == "public"
            and location_visibility == "public"
        )
        can_show_to_connection = (
            viewer.is_authenticated
            and viewer.pk in connected_user_ids
            and setting.visibility in ("public", "connections")
            and location_visibility == "connections"
        )
        profile.show_location = (
            bool(profile.location)
            and setting.location_sharing != "none"
            and "location" not in hidden_sections
            and (can_show_publicly or can_show_to_connection)
        )
    return profiles

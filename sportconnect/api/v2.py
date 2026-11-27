"""API v2 — JWT-authenticated JSON endpoints for scripted/mobile clients.

Mounted under ``/api/v2/``. Auth is ``Authorization: Bearer <access>``
(simplejwt) with session auth as a fallback for browser-based clients.
Token endpoints live at ``/api/v2/auth/token/`` and ``.../refresh/``.
"""
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

User = get_user_model()


class SportConnectTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Adds the account role to the token response for client-side gating."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["signup_role"] = user.signup_role
        return token


class TokenObtainView(TokenObtainPairView):
    serializer_class = SportConnectTokenObtainPairSerializer
    permission_classes = [AllowAny]


class V2UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name",
            "signup_role", "is_email_verified", "date_joined",
        ]
        read_only_fields = fields


class V2PostSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    author = serializers.CharField(source="author.username")
    body = serializers.CharField()
    post_type = serializers.CharField()
    status = serializers.CharField()
    published_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    reaction_count = serializers.IntegerField()
    comment_count = serializers.IntegerField()
    url = serializers.SerializerMethodField()

    def get_url(self, obj):
        try:
            return obj.get_absolute_url()
        except Exception:
            return ""


class V2NotificationSerializer(serializers.Serializer):
    public_id = serializers.UUIDField()
    kind = serializers.CharField()
    title = serializers.CharField()
    body = serializers.CharField(allow_blank=True)
    url = serializers.CharField(allow_blank=True)
    actor = serializers.CharField(source="actor.username", allow_null=True)
    is_read = serializers.BooleanField()
    created_at = serializers.DateTimeField()


class V2MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(V2UserSerializer(request.user).data)


class V2PostListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from posts.models import Post

        qs = (
            Post.objects.published()
            .visible_to(request.user)
            .select_related("author")
            .order_by("-published_at", "-created_at")
        )
        limit = min(int(request.query_params.get("limit", 20)), 100)
        offset = max(int(request.query_params.get("offset", 0)), 0)
        page = list(qs[offset:offset + limit])
        return Response({
            "count": qs.count(),
            "results": V2PostSerializer(page, many=True).data,
        })

    def post(self, request):
        from posts.models import Post

        body = (request.data.get("body") or "").strip()
        post_type = request.data.get("post_type") or Post.PostType.TRAINING_UPDATE
        if not body:
            return Response({"detail": "body is required."}, status=status.HTTP_400_BAD_REQUEST)
        if post_type not in Post.PostType.values:
            return Response({"detail": "Invalid post_type."}, status=status.HTTP_400_BAD_REQUEST)
        post = Post.objects.create(
            author=request.user,
            body=body,
            post_type=post_type,
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        return Response(V2PostSerializer(post).data, status=status.HTTP_201_CREATED)


class V2FeedView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from discovery.scoring import feed_item_payload, flatten_feed
        from discovery.services import build_algorithm_feed

        limit = min(int(request.query_params.get("limit", 30)), 100)
        feed = build_algorithm_feed(request.user, limit=max(limit * 2, 30))
        items = [feed_item_payload(i) for i in flatten_feed(feed, limit=limit)]
        return Response({"count": len(items), "results": items})


class V2NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from notifications.models import Notification

        qs = (
            Notification.objects.filter(recipient=request.user)
            .select_related("actor")
            .order_by("-created_at")
        )
        unread_only = request.query_params.get("unread") in ("1", "true", "yes")
        if unread_only:
            qs = qs.filter(is_read=False)
        limit = min(int(request.query_params.get("limit", 20)), 100)
        offset = max(int(request.query_params.get("offset", 0)), 0)
        page = list(qs[offset:offset + limit])
        return Response({
            "unread_count": Notification.objects.filter(
                recipient=request.user, is_read=False
            ).count(),
            "results": V2NotificationSerializer(page, many=True).data,
        })


class V2NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from notifications.models import Notification

        updated = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True, read_at=timezone.now())
        return Response({"marked_read": updated})

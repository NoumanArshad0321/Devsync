"""Auth + organisation endpoints.

Auth: POST /auth/register/, /auth/login/, /auth/refresh/,
      POST /auth/logout/ (blacklists the refresh token), GET /auth/me/.
Organisations: /organizations/ — a user only ever sees organisations
they belong to. Non-members get 404, never 403, so the API does not
leak whether an organisation exists.
"""
from django.contrib.auth import get_user_model
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.common.models import log_activity

from .models import Organization, OrganizationMembership
from .permissions import get_org_role, is_org_admin
from .serializers import (
    InviteSerializer,
    OrganizationMembershipSerializer,
    OrganizationSerializer,
    RegisterSerializer,
    UserProfileSerializer,
    UserSerializer,
)

User = get_user_model()


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    # Phase 6 — stricter rate limit for account creation (see settings).
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": UserSerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    """JWT login. Returns access + refresh tokens and the user object."""

    # Phase 6 — stricter rate limit for login attempts (see settings),
    # so password guessing cannot run unchecked.
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            try:
                user = User.objects.get(username=request.data.get("username"))
                response.data["user"] = UserSerializer(user).data
            except User.DoesNotExist:
                pass
        return response


class LogoutView(APIView):
    """Blacklist the supplied refresh token so it cannot be reused.

    AllowAny: the refresh token itself is the credential here — the
    caller may not hold a valid access token at logout time.
    """

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            return Response(
                {"error": {"code": "required", "message": "A refresh token is required.", "details": {}}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            RefreshToken(refresh_token).blacklist()
        except Exception:
            return Response(
                {"error": {"code": "invalid_token", "message": "That refresh token is invalid.", "details": {}}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """GET: current user + profile. PATCH: update profile / name."""

    def get(self, request):
        return Response(
            {"user": UserSerializer(request.user).data, "profile": UserProfileSerializer(request.user.profile).data}
        )

    def patch(self, request):
        profile_data = request.data.get("profile", {})
        profile_serializer = UserProfileSerializer(
            request.user.profile, data=profile_data, partial=True
        )
        profile_serializer.is_valid(raise_exception=True)
        profile_serializer.save()
        user_serializer = UserSerializer(request.user, data=request.data, partial=True)
        user_serializer.is_valid(raise_exception=True)
        user_serializer.save()
        return Response(
            {"user": user_serializer.data, "profile": UserProfileSerializer(request.user.profile).data}
        )


class OrganizationViewSet(viewsets.ModelViewSet):
    serializer_class = OrganizationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["name"]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        # Only organisations the user belongs to — this is what makes
        # a non-member's request return 404 instead of leaking data.
        return Organization.objects.filter(memberships__user=self.request.user).distinct()

    def perform_create(self, serializer):
        org = serializer.save(created_by=self.request.user)
        # The creator becomes the organisation admin.
        OrganizationMembership.objects.create(
            organization=org, user=self.request.user, role="admin"
        )
        log_activity(self.request.user, "organization.created", org, details={"name": org.name})

    def perform_update(self, serializer):
        if not is_org_admin(self.request.user, self.get_object()):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Only an organisation admin can edit the organisation.")
        serializer.save()

    def perform_destroy(self, instance):
        if not is_org_admin(self.request.user, instance):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Only an organisation admin can delete the organisation.")
        instance.delete()

    @action(detail=True, methods=["get"])
    def members(self, request, pk=None):
        org = self.get_object()
        memberships = org.memberships.select_related("user")
        return Response(OrganizationMembershipSerializer(memberships, many=True).data)

    @action(detail=True, methods=["post"], url_path="invite")
    def invite(self, request, pk=None):
        """Add an existing user to this organisation. Admins and
        managers may invite; developers may not."""
        org = self.get_object()
        if get_org_role(request.user, org) not in ("admin", "manager"):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Only an admin or manager can invite members.")
        serializer = InviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            if data.get("email"):
                invited = User.objects.get(email=data["email"])
            else:
                invited = User.objects.get(username=data["username"])
        except User.DoesNotExist:
            return Response(
                {"error": {"code": "not_found", "message": "No user with that email or username exists yet.", "details": {}}},
                status=status.HTTP_404_NOT_FOUND,
            )
        membership, created = OrganizationMembership.objects.get_or_create(
            organization=org, user=invited, defaults={"role": data["role"]}
        )
        if not created:
            membership.role = data["role"]
            membership.save()
        log_activity(request.user, "organization.member_invited", org,
                     details={"invited": invited.username, "role": membership.role})
        if created:
            from apps.notifications.services import notify

            notify(
                invited, "project_invitation",
                f"You were invited to {org.name}",
                f"{request.user.username} invited you to join {org.name} as {membership.role}.",
                link="/projects",
            )
        return Response(OrganizationMembershipSerializer(membership).data, status=status.HTTP_201_CREATED)


# Backwards-compatible names for the URL config.
refresh_view = TokenRefreshView.as_view()

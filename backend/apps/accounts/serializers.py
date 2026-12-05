from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Organization, OrganizationMembership, UserProfile

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "date_joined"]
        read_only_fields = fields


class UserProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = UserProfile
        fields = ["id", "user", "skills", "capacity_hours_per_week", "bio"]


class RegisterSerializer(serializers.ModelSerializer):
    """Create a user. Password is write-only and hashed by Django."""

    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "password"]

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)  # Django's default hashing (PBKDF2)
        user.save()
        return user


class OrganizationSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = ["id", "name", "slug", "created_by", "member_count", "created_at", "updated_at"]
        read_only_fields = ["id", "slug", "created_by", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.memberships.count()


class OrganizationMembershipSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = OrganizationMembership
        fields = ["id", "organization", "user", "username", "email", "role", "joined_at"]
        read_only_fields = ["id", "joined_at"]


class InviteSerializer(serializers.Serializer):
    """Invite an existing user into an organisation by email or username.

    Phase 2 only: the user must already have an account. Email
    invitations for people without an account are a later phase.
    """

    email = serializers.EmailField(required=False)
    username = serializers.CharField(required=False)
    role = serializers.ChoiceField(choices=OrganizationMembership.ROLE_CHOICES, default="developer")

    def validate(self, attrs):
        if not attrs.get("email") and not attrs.get("username"):
            raise serializers.ValidationError("Provide an email or a username.")
        return attrs

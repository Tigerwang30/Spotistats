from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from starlette.responses import RedirectResponse

from ..config import settings
from ..models.user import User
from ..models.play_history import PlayHistory
from ..models.invite import Invite
from ..models.friendship import Friendship


class BasicAuthBackend(AuthenticationBackend):
    async def authenticate(self, request: Request) -> bool:
        token = request.session.get("admin_authenticated")
        return token is True

    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")
        if username == settings.ADMIN_USERNAME and password == settings.ADMIN_PASSWORD:
            request.session["admin_authenticated"] = True
            return True
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True


class UserAdmin(ModelView, model=User):
    name = "User"
    name_plural = "Users"
    icon = "fa-solid fa-user"
    column_list = [User.spotify_id, User.display_name, User.is_active, User.token_expires_at, User.invite_code_used, User.created_at]
    column_searchable_list = [User.spotify_id, User.display_name]
    column_sortable_list = [User.created_at, User.is_active]
    column_default_sort = [(User.created_at, True)]
    form_columns = [User.is_active, User.invite_code_used]


class PlayHistoryAdmin(ModelView, model=PlayHistory):
    name = "Play History"
    name_plural = "Play History"
    icon = "fa-solid fa-music"
    column_list = [PlayHistory.user_id, PlayHistory.track_name, PlayHistory.artist_name, PlayHistory.played_at, PlayHistory.duration_ms]
    column_searchable_list = [PlayHistory.track_name, PlayHistory.artist_name]
    column_sortable_list = [PlayHistory.played_at]
    column_default_sort = [(PlayHistory.played_at, True)]
    can_create = False
    can_edit = False
    can_delete = False


class InviteAdmin(ModelView, model=Invite):
    name = "Invite"
    name_plural = "Invites"
    icon = "fa-solid fa-envelope"
    column_list = [Invite.code, Invite.created_by, Invite.used_by, Invite.expires_at, Invite.created_at]
    column_sortable_list = [Invite.created_at, Invite.expires_at]
    column_default_sort = [(Invite.created_at, True)]
    form_columns = [Invite.code, Invite.expires_at]


class FriendshipAdmin(ModelView, model=Friendship):
    name = "Friendship"
    name_plural = "Friendships"
    icon = "fa-solid fa-users"
    column_list = [Friendship.requester_id, Friendship.receiver_id, Friendship.status, Friendship.created_at]
    can_create = False


def create_admin(app, engine) -> Admin:
    auth_backend = BasicAuthBackend(secret_key=settings.JWT_SECRET)
    admin = Admin(app=app, engine=engine, authentication_backend=auth_backend)
    admin.add_view(UserAdmin)
    admin.add_view(PlayHistoryAdmin)
    admin.add_view(InviteAdmin)
    admin.add_view(FriendshipAdmin)
    return admin

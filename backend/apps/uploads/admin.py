from apps.core.admin import ReadOnlyAdmin, admin
from apps.uploads.models import Media


@admin.register(Media)
class MediaAdmin(ReadOnlyAdmin):
    list_display = ("id", "purpose", "status", "mime_type", "owner", "created_at")
    list_filter = ("purpose", "status", "mime_type")
    search_fields = ("id", "phash")
    # L'emplacement de l'original privé n'est pas affiché.
    exclude = ("original_key",)

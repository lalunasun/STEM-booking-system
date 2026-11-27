from datetime import datetime


def room_for_thing_on_date(thing, on_date=None):
    """Resolve the room that owned a class on a specific calendar date."""
    if not thing or not thing.tag_id or not on_date:
        return thing.tag if thing else None
    if isinstance(on_date, datetime):
        on_date = on_date.date()

    cached = getattr(thing, '_room_migration_history', None)
    if cached is None:
        prefetched = getattr(thing, '_prefetched_objects_cache', {})
        cached = prefetched.get('room_migrations')
    migrations = cached if cached is not None else thing.room_migrations.all()
    future_migrations = [
        migration for migration in migrations
        if migration.is_active and migration.effective_date > on_date
    ]
    if not future_migrations:
        return thing.tag
    return min(
        future_migrations,
        key=lambda migration: (migration.effective_date, migration.id),
    ).source_room

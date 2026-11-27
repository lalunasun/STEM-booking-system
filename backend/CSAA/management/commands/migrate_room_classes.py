from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from CSAA.models import Order, RoomCoursePermission, RoomMigration, Tag, Thing
from CSAA.time_slots import normalized_time_range


def _one_room(title):
    rooms = list(Tag.objects.filter(title__iexact=title))
    if len(rooms) != 1:
        raise CommandError(f'Expected exactly one room named {title!r}, found {len(rooms)}')
    return rooms[0]


def _time_key(thing):
    return normalized_time_range(thing.time.time if thing.time else '') or ''


class Command(BaseCommand):
    help = 'Preview or apply an auditable move of every class session from one room to another.'

    def add_arguments(self, parser):
        parser.add_argument('--source-room', required=True)
        parser.add_argument('--target-room', required=True)
        parser.add_argument('--effective-date', required=True)
        parser.add_argument('--teacher', default='')
        parser.add_argument('--reference', required=True)
        parser.add_argument('--note', default='')
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            effective_date = date.fromisoformat(options['effective_date'])
        except (TypeError, ValueError):
            raise CommandError('effective-date must use YYYY-MM-DD')

        source = _one_room(options['source_room'])
        target = _one_room(options['target_room'])
        if source.id == target.id:
            raise CommandError('Source and target rooms must be different')

        reference = options['reference'].strip()
        teacher_name = options['teacher'].strip()
        note = options['note'].strip()
        migration = RoomMigration.objects.filter(reference=reference).first()

        if migration:
            if migration.source_room_id != source.id or migration.target_room_id != target.id:
                raise CommandError('The existing migration reference belongs to different rooms')
            things = list(migration.affected_things.select_related('time').order_by('id'))
            mode = 'update existing migration'
        else:
            things = list(Thing.objects.filter(tag=source).select_related('time').order_by('id'))
            mode = 'create migration'

        if not things:
            raise CommandError('No class sessions were found for this migration')

        enrollment_records = Order.objects.filter(
            thing_id__in=[thing.id for thing in things],
            child__isnull=False,
            status__in=[2, 6],
        ).distinct()
        enrolled_thing_ids = set(enrollment_records.values_list('thing_id', flat=True))
        exact_target_keys = {
            ((thing.title or '').strip().casefold(), thing.day or '', _time_key(thing))
            for thing in Thing.objects.filter(tag=target).select_related('time')
            if not migration or thing.id not in {item.id for item in things}
        }
        duplicate_things = [
            thing for thing in things
            if ((thing.title or '').strip().casefold(), thing.day or '', _time_key(thing)) in exact_target_keys
        ]
        if duplicate_things and not migration:
            labels = ', '.join(
                f'{thing.title} {thing.day} {_time_key(thing)}' for thing in duplicate_things[:10]
            )
            raise CommandError(f'Target room already contains duplicate class sessions: {labels}')

        source_rules = list(
            RoomCoursePermission.objects.filter(room=source)
            .prefetch_related('courses')
            .select_related('term')
        )
        snapshot = {
            'source_room': source.title,
            'target_room': target.title,
            'effective_date': effective_date.isoformat(),
            'teacher_name': teacher_name,
            'class_sessions': len(things),
            'available_sessions': sum(thing.status == '0' for thing in things),
            'unavailable_sessions': sum(thing.status == '1' for thing in things),
            'sessions_with_enrollment_records': len(enrolled_thing_ids),
            'empty_sessions': len(things) - len(enrolled_thing_ids),
            'enrollment_records': enrollment_records.count(),
            'permission_rules_merged': len(source_rules),
        }

        self.stdout.write(f'Mode: {mode}')
        self.stdout.write(f'Reference: {reference}')
        self.stdout.write(f'Rooms: {source.title} -> {target.title}')
        self.stdout.write(f'Effective date: {effective_date}')
        self.stdout.write(f'Class teacher: {teacher_name or "not assigned"}')
        for key, value in snapshot.items():
            if key not in {'source_room', 'target_room', 'effective_date', 'teacher_name'}:
                self.stdout.write(f'{key}: {value}')

        if not options['apply']:
            self.stdout.write('Preview only. Pass --apply to save.')
            return

        with transaction.atomic():
            locked_ids = list(
                Thing.objects.select_for_update()
                .filter(id__in=[thing.id for thing in things])
                .values_list('id', flat=True)
            )
            if len(locked_ids) != len(things):
                raise CommandError('One or more class sessions changed during migration')

            migration, _ = RoomMigration.objects.update_or_create(
                reference=reference,
                defaults={
                    'source_room': source,
                    'target_room': target,
                    'effective_date': effective_date,
                    'teacher_name': teacher_name,
                    'note': note,
                    'snapshot': snapshot,
                    'is_active': True,
                },
            )
            migration.affected_things.set(locked_ids)
            Thing.objects.filter(id__in=locked_ids).update(
                tag=target,
                teacher_name=teacher_name,
            )

            for source_rule in source_rules:
                target_rule, _ = RoomCoursePermission.objects.get_or_create(
                    room=target,
                    term=source_rule.term,
                )
                target_rule.courses.add(*source_rule.courses.all())
                if note:
                    target_rule.note = ' | '.join(
                        value for value in [target_rule.note, note] if value
                    )[:500]
                    target_rule.save(update_fields=['note', 'updated_at'])

        self.stdout.write(self.style.SUCCESS(
            f'Migration {reference} saved: {len(things)} class sessions now use {target.title}; '
            f'history before {effective_date} resolves to {source.title}.'
        ))

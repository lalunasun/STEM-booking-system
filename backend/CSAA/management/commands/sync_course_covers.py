from django.core.management.base import BaseCommand

from CSAA.models import Thing


COURSE_COVERS = {
    '3D Modelling': 'cover/course_3d.svg',
    'AI': 'cover/course_ai.svg',
    'AP CSA': 'cover/course_ap_csa.svg',
    'C++': 'cover/course_cpp.svg',
    "Dr. Joel's Writing Skills & Public Speaking": 'cover/course_writing.svg',
    'Java': 'cover/course_java.svg',
    'Spark Maths': 'cover/course_spark_maths.svg',
    'Tech Innovator': 'cover/course_tech_innovator.svg',
    'VEX IQ': 'cover/course_vex_iq.svg',
    'VEX V5': 'cover/course_vex_v5.svg',
    'WeDo': 'cover/course_wedo.svg',
}


class Command(BaseCommand):
    help = 'Preview or apply the standard course cover mapping.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        changes = []
        for title, cover in COURSE_COVERS.items():
            rows = Thing.objects.filter(title=title).exclude(cover=cover)
            count = rows.count()
            if count:
                changes.append((title, cover, count))
                if options['apply']:
                    rows.update(cover=cover)
        for title, cover, count in changes:
            self.stdout.write(f'{title}: {count} rows -> {cover}')
        self.stdout.write(self.style.SUCCESS(
            f'{"Applied" if options["apply"] else "Preview"}: {sum(item[2] for item in changes)} rows'
        ))

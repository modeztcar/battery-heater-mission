Поточна ревізія: revi/. Старі scripts/revg,revh та кореневі генератори збережені як історія; не запускати їх поверх RevI.
Порядок геометрії: revi/update_mechanics.py → revi/repair_tft_routes.py → revi/check_mechanics.py → revi/assemble_step.py.
Потім update_docs_bom.py → make_package_docs.py → build_procurement.py. Для рендерів VTK: .venv із cadquery/vtk/Pillow/reportlab/openpyxl.
Нативні операції: native_pipeline.py --allow-low-memory лише за окремим дозволом власника; поетапно convert,assemble,pack. Конвертовані деталі звіряються за геометрією.
finalize_native.py після relocation_test.py; build_viewer_data.py → build_html.py; test_viewer.cjs перевіряє file:// без мережі; validate_release.py і package_release.py завершують пакет.
Не перезаписувати випущені архіви попередніх ревізій.

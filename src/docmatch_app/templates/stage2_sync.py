"""Session-bound Stage 2 policy; never read reference values from validation proof."""
import copy
from docmatch_app.templates.template_integration import ensure_active_pdf
from docmatch_app.templates.comparison_settings import compare_values, default_rule
from docmatch_app.core.extraction.visual_field_engine import page_rect


def stage2_hints(template, pdf, fields, summary):
    result = copy.deepcopy(summary)
    if not template:
        return result
    digest = ensure_active_pdf(template, pdf)
    for hint in result.values():
        hint['template_pdf_sha256'] = digest
    for field in template['fields']:
        name = field['name']
        if name not in fields:
            continue
        hint = result.setdefault(name, {})
        hint['template_rule'] = copy.deepcopy(template.get('comparison_rules', {}).get(name, default_rule(name)))
        hint['template_regions'] = copy.deepcopy(field['regions'])
        hint['template_pdf_sha256'] = digest
    return result


def template_candidate(doc, hint, extract, profile):
    regions = hint['template_regions']
    # Stage 2 currently supports one rectangle per side. Never silently collapse multiple regions.
    if len(regions) != 1:
        return []
    region = regions[0]
    page = doc[region[0]]
    rect = page_rect(region, page.rect.width, page.rect.height)
    return [dict(page=region[0], rect=rect, reason='Validated template region', score=1.0,
                 extraction=extract(page, rect, profile))]


def stage2_status(field, hint, a, b):
    outcome = compare_values(field, hint['template_rule'], a, b)
    # Nonzero tolerance is review, as in Stage 1, not an exact match.
    return {'match':'MATCH', 'different':'MISMATCH'}.get(outcome['status'], 'PERLU_VERIFIKASI')

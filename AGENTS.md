# AGENTS.md — ContentFlow

## 1. Project Overview

ContentFlow is a Django-based content publishing website (CMS) with a public-facing article website and Django Admin for content management.

Keep the existing architecture simple, maintainable, and suitable for the MVP.

## 2. Technology Stack

- Backend: Python + Django 6.1.2
- Database: PostgreSQL
- Frontend: Django Templates + Tailwind CSS 3.4.17 + Vanilla JavaScript
- CSS build: Tailwind CLI
- Static files: Django static files system

Do not introduce React, Vue, Bootstrap, or another frontend framework.

Do not add dependencies unless a clear requirement justifies them.

## 3. Architecture Rules

- Follow the existing Django app structure.
- Reuse existing models, views, URL patterns, templates, and components.
- Keep business logic in the appropriate Django backend layer.
- Use Django template URL tags instead of hardcoded internal URLs.
- Preserve existing public and admin functionality.
- Do not introduce unnecessary abstractions or architectural changes.

## 4. Frontend Rules

- Use Django Templates for page rendering.
- Use Tailwind CSS utilities for styling.
- Use Vanilla JavaScript for browser interactions.
- Do not introduce frontend frameworks or component libraries.

### CSS workflow

- Tailwind configuration: `tailwind.config.js`
- Tailwind source: `content/static/content/css/tailwind-source.css`
- Generated stylesheet: `content/static/content/css/tailwind.css`
- Shared layout and styles: `content/templates/base.html`

Edit source files, not generated CSS files directly.

Build CSS using:

`npm run build:css`

Before modifying any stylesheet, verify that it is actually loaded and used by the relevant pages.

Do not assume that an existing CSS file is active.

## 5. Design Rules

- Follow `DESIGN_SYSTEM.md`.
- Preserve ContentFlow's editorial and magazine-inspired visual identity.
- Maintain consistent typography, colors, spacing, borders, and shadows.
- Prioritize readability and visual hierarchy.
- Support Persian language and RTL layout.
- Ensure responsive behavior on mobile, tablet, and desktop.
- Preserve accessibility, keyboard navigation, and reduced-motion support.

Update `DESIGN_SYSTEM.md` when an intentional design-system change is made.

## 6. Backend and Database Rules

- Use Django ORM for database operations.
- Preserve existing model relationships and business rules.
- Do not modify models or create migrations unless the requested feature requires database changes.
- Do not change database configuration without a clear requirement.
- Preserve the existing `DATABASE_URL` and `DB_*` configuration behavior.
- Public article pages must not expose draft articles.

## 7. Security

- Never hardcode secrets, credentials, or API keys.
- Never commit `.env` files or sensitive configuration.
- Do not weaken authentication, authorization, CSRF, or production security settings.
- Validate user input through appropriate Django mechanisms.

## 8. Development Workflow

For every task:

1. Inspect only the files relevant to the requested change.
2. Understand existing behavior before modifying it.
3. Make the smallest reasonable change.
4. Avoid unrelated refactoring or formatting.
5. Preserve existing functionality.
6. Run relevant checks and tests.

Useful commands:

- Django checks: `python manage.py check`
- Django tests: `python manage.py test`
- CSS build: `npm run build:css`

Run only the checks relevant to the changes, unless broader verification is requested.

## 9. Git Rules

- Do not commit or push unless explicitly requested.
- Never use `git add .` or stage unrelated files.
- Do not overwrite or discard existing user changes.
- Keep changes focused and reviewable.

## 10. Completion Report

After completing a task, provide a concise report containing:

- Files changed.
- Summary of changes.
- Checks or tests performed and their results.
- Any remaining issues or limitations.

Do not provide lengthy explanations unless requested.

## 11. General Principles

- Prefer simplicity over unnecessary complexity.
- Follow KISS and YAGNI.
- Do not implement features outside the requested scope.
- Do not assume requirements that have not been specified.
- Ask for clarification only when an important implementation decision cannot be safely inferred.
- Prioritize maintainability, security, and consistency with the existing project.
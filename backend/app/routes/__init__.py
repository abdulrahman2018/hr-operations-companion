def register_blueprints(app):
    from app.routes.attendance import bp as attendance_bp
    from app.routes.backups import bp as backups_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.dashboard import bp as dashboard_bp
    from app.routes.departments import bp as departments_bp
    from app.routes.employees import bp as employees_bp
    from app.routes.hr_suite import bp as hr_suite_bp
    from app.routes.leaves import bp as leaves_bp
    from app.routes.notifications import bp as notifications_bp
    from app.routes.payroll import bp as payroll_bp
    from app.routes.registrations import bp as registrations_bp
    from app.routes.reports import bp as reports_bp
    from app.routes.schedules import bp as schedules_bp
    from app.routes.settings import bp as settings_bp
    from app.routes.team_leaders import bp as team_leaders_bp
    from app.routes.uploads import bp as uploads_bp
    from app.routes.users import bp as users_bp
    from app.routes.enrollment_documents import bp as enrollment_documents_bp
    from app.routes.jobs import bp as jobs_bp
    from app.routes.realtime import bp as realtime_bp
    from app.routes.workforce_calendar import bp as workforce_calendar_bp
    from app.routes.help import bp as help_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(dashboard_bp, url_prefix="/api/dashboard")
    app.register_blueprint(help_bp, url_prefix="/api/help")
    app.register_blueprint(employees_bp, url_prefix="/api/employees")
    app.register_blueprint(hr_suite_bp, url_prefix="/api/hr")
    app.register_blueprint(departments_bp, url_prefix="/api/departments")
    app.register_blueprint(attendance_bp, url_prefix="/api/attendance")
    app.register_blueprint(backups_bp, url_prefix="/api/backups")
    app.register_blueprint(leaves_bp, url_prefix="/api/leaves")
    app.register_blueprint(notifications_bp, url_prefix="/api/notifications")
    app.register_blueprint(payroll_bp, url_prefix="/api/payroll")
    app.register_blueprint(users_bp, url_prefix="/api/users")
    app.register_blueprint(registrations_bp, url_prefix="/api/registrations")
    app.register_blueprint(reports_bp, url_prefix="/api/reports")
    app.register_blueprint(schedules_bp, url_prefix="/api/schedules")
    app.register_blueprint(settings_bp, url_prefix="/api/settings")
    app.register_blueprint(team_leaders_bp, url_prefix="/api/team-leaders")
    app.register_blueprint(uploads_bp, url_prefix="/api/uploads")
    app.register_blueprint(enrollment_documents_bp, url_prefix="/api/enrollment")
    app.register_blueprint(jobs_bp, url_prefix="/api/jobs")
    app.register_blueprint(realtime_bp, url_prefix="/api/realtime")
    app.register_blueprint(workforce_calendar_bp, url_prefix="/api/workforce-calendar")

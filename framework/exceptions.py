class BusinessRuleException(Exception):
    """
    Business rule exception: the item becomes FAILED, with no retry and no application restart.

    Any other exception is treated as a System Exception (with retry and restart),
    as in the ReFramework. That's why there is no SystemException class.
    """
    pass

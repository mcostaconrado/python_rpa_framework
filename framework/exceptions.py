class BusinessRuleException(Exception):
    """
    Exceção de regra de negócio: o item fica FAILED, sem retry e sem reiniciar as aplicações.

    Qualquer outra exceção é tratada como System Exception (com retry e reinício),
    como no ReFramework. Por isso não existe uma classe SystemException.
    """
    pass

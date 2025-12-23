import ssl

def create_unverified_context():
    """
    创建一个不验证SSL证书的上下文
    用于解决Python 3.13中的证书验证问题
    
    Returns:
        ssl.SSLContext: 不验证证书的SSL上下文
    """
    return ssl._create_unverified_context() 
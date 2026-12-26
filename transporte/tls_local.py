"""Contraste TLS 1.3 opcional con cryptography 44 y sin archivos de claves."""
import ssl
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.bindings.openssl.binding import Binding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from transporte import Link, Session, sample, threshold


def identity():
    """Crea una identidad de prueba efimera para un dominio reservado."""
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "gps.invalid")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("gps.invalid")]), False)
            .sign(key, hashes.SHA256()))
    return (cert.public_bytes(serialization.Encoding.PEM),
            key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption()))


def measure():
    """Conecta dos BIO en memoria y mide los vuelos previos a los tickets."""
    cert, key = identity()
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.minimum_version = client.maximum_version = ssl.TLSVersion.TLSv1_3
    client.load_verify_locations(cadata=cert.decode("ascii"))
    rx, tx = ssl.MemoryBIO(), ssl.MemoryBIO()
    peer = client.wrap_bio(rx, tx, server_hostname="gps.invalid")

    # El servidor usa BIO de OpenSSL para cargar el PEM sin rutas de disco.
    binding = Binding()
    ffi, lib = binding.ffi, binding.lib

    def owned(pointer, release):
        """Libera cada objeto cuando deja de usarse."""
        if pointer == ffi.NULL:
            raise RuntimeError("OpenSSL")
        return ffi.gc(pointer, release)

    ctx = owned(lib.SSL_CTX_new(lib.TLS_server_method()), lib.SSL_CTX_free)
    for data, read, free, install in (
        (cert, lib.PEM_read_bio_X509, lib.X509_free, lib.SSL_CTX_use_certificate),
        (key, lib.PEM_read_bio_PrivateKey, lib.EVP_PKEY_free, lib.SSL_CTX_use_PrivateKey),
    ):
        source = owned(lib.BIO_new_mem_buf(data, len(data)), lib.BIO_free)
        item = owned(read(source, ffi.NULL, ffi.NULL, ffi.NULL), free)
        if install(ctx, item) != 1:
            raise RuntimeError("identidad")
    server = owned(lib.SSL_new(ctx), lib.SSL_free)
    incoming, outgoing = lib.BIO_new(lib.BIO_s_mem()), lib.BIO_new(lib.BIO_s_mem())
    lib.SSL_set_bio(server, incoming, outgoing)
    lib.SSL_set_accept_state(server)

    def transfer():
        """Entrega al servidor todo el vuelo saliente del cliente."""
        data = tx.read()
        if lib.BIO_write(incoming, data, len(data)) != len(data):
            raise RuntimeError("transferencia")
        return len(data)

    try:
        peer.do_handshake()
    except ssl.SSLWantReadError:
        pass
    first = transfer()
    result = lib.SSL_do_handshake(server)
    if lib.SSL_get_error(server, result) != lib.SSL_ERROR_WANT_READ:
        raise RuntimeError("saludo inicial")
    address = ffi.new("char **")
    second = lib.BIO_get_mem_data(outgoing, address)
    rx.write(bytes(ffi.buffer(address[0], second)))
    peer.do_handshake()
    third = transfer()
    if lib.SSL_do_handshake(server) != 1 or peer.version() != "TLSv1.3":
        raise RuntimeError("saludo incompleto")
    return first, second, third


if __name__ == "__main__":
    flights = measure()
    session = Session(Link())
    session.request([sample(0)], flights)
    print(ssl.OPENSSL_VERSION, flights, threshold(flights), session.stage)

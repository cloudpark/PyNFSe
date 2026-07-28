# -*- coding: utf-8 -*-
"""Golden-vector test for the alphanumeric-CNPJ document clean used at the
Curitiba serialization sites (PyNFSe/nfse/pr/curitiba/serializacao.py).

PyXB is not required to run this: the real ``_limpar_documento`` function is
extracted from the source module via ``ast`` and exec'd in isolation (it only
depends on ``re``), so we exercise the production code, not a hand-copied mirror.

Run standalone:  python3 tests/pr/curitiba/test_documento_clean_golden.py
"""
import ast
import os
import re
import unittest

_SERIAL = os.path.join(
    os.path.dirname(__file__), '..', '..', '..',
    'PyNFSe', 'nfse', 'pr', 'curitiba', 'serializacao.py',
)


def _load_limpar_documento():
    """Extract `_limpar_documento` (+ its `_MASCARA_DOCUMENTO` regex) from the
    real serializacao module without importing pyxb."""
    with open(os.path.abspath(_SERIAL), 'r') as fh:
        tree = ast.parse(fh.read())

    wanted = {'_limpar_documento', '_MASCARA_DOCUMENTO'}
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            nodes.append(node)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in wanted:
                    nodes.append(node)

    module = ast.Module(body=nodes, type_ignores=[])
    ns = {'re': re}
    exec(compile(module, _SERIAL, 'exec'), ns)
    assert '_limpar_documento' in ns, 'helper not found in serializacao.py'
    return ns['_limpar_documento']


limpar = _load_limpar_documento()


class DocumentoCleanGoldenTestCase(unittest.TestCase):

    def test_golden_clean_vectors(self):
        # masked alphanumeric -> punctuation stripped, letters kept, uppercased
        self.assertEqual(limpar('12.ABC.345/01DE-35'), '12ABC34501DE35')
        self.assertEqual(limpar('AB.12C.D34/EFGH-83'), 'AB12CD34EFGH83')
        # lowercase alphanumeric -> uppercased, letters survive
        self.assertEqual(limpar('12abc34501de35'), '12ABC34501DE35')
        self.assertEqual(limpar(' 12abc34501de35 '), '12ABC34501DE35')

    def test_numeric_byte_identity(self):
        # legacy numeric CNPJ already clean -> returned byte-identical
        self.assertEqual(limpar('11222333000181'), '11222333000181')
        # the value used by the existing serialization fixtures must not change
        self.assertEqual(limpar('12345678000123'), '12345678000123')
        # masked numeric CPF/CNPJ -> only the mask removed, length preserved
        self.assertEqual(limpar('12.345.678/0001-23'), '12345678000123')
        self.assertEqual(limpar('529.982.247-25'), '52998224725')

    def test_dv_invalid_vectors_pass_through_cleaner(self):
        # These three golden vectors are DV-invalid under the RFB IN 2.229/2024
        # check-digit algorithm (12ABC34501DE34 = wrong DV, 00000000000000 =
        # all-zeros, 12ABC34501DEA5 = letter in a DV position). This
        # serialization library performs NO DV validation, so per Rule 5 no
        # invalidity can be asserted here -- the cleaner must still return them
        # unchanged (14 raw chars, letters preserved, never numeric-cast).
        self.assertEqual(limpar('12ABC34501DE34'), '12ABC34501DE34')
        self.assertEqual(limpar('00000000000000'), '00000000000000')
        self.assertEqual(limpar('12ABC34501DEA5'), '12ABC34501DEA5')
        for raw in ('12ABC34501DE34', '12ABC34501DEA5'):
            cleaned = limpar(raw)
            self.assertEqual(len(cleaned), 14)
            self.assertTrue(any(c.isalpha() for c in cleaned), 'letters were stripped')
        self.assertEqual(len(limpar('00000000000000')), 14)

    def test_letters_never_stripped_nor_numeric_cast(self):
        cleaned = limpar('12ABC34501DE35')
        self.assertEqual(cleaned, '12ABC34501DE35')
        self.assertTrue(any(c.isalpha() for c in cleaned), 'letters were stripped')
        self.assertIsInstance(cleaned, str)

    def test_raw_length_preserved_for_dispatch(self):
        # CPF raw length 11 vs CNPJ raw length 14 must survive the clean so the
        # PyXB CpfCnpj element dispatches correctly (by raw char count).
        self.assertEqual(len(limpar('529.982.247-25')), 11)
        self.assertEqual(len(limpar('12.ABC.345/01DE-35')), 14)

    def test_none_preserved(self):
        self.assertIsNone(limpar(None))


if __name__ == '__main__':
    unittest.main(verbosity=2)

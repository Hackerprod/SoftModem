"""Cross-check only the SIB1 field reader with synthetic pycrate UPER messages."""
from ctypes import CDLL, Structure, c_int, c_uint, c_bool, byref
from pycrate_asn1dir import RRCLTE
import sys

class Network(Structure):
    _fields_ = [(name,c_int) for name in ("mcc","mnc","digits")]

class Fields(Structure):
    _fields_ = [("count",c_int),("band",c_int),("networks",Network*6),
                ("area",c_uint),("cell",c_uint),("barred",c_bool),("tdd",c_bool)]

decode = CDLL(sys.argv[1]).sib1_cell
schema = RRCLTE.EUTRA_RRC_Definitions.BCCH_DL_SCH_Message
for band in (1, 4, 63):
    for mnc in ([0,1], [0,0,1]):
        network = {"plmn-Identity":{"mcc":[0,0,1],"mnc":mnc},
                   "cellReservedForOperatorUse":"notReserved"}
        access = {"plmn-IdentityList":[network],"trackingAreaCode":(42,16),
                  "cellIdentity":(123,28),"cellBarred":"notBarred",
                  "intraFreqReselection":"allowed","csg-Indication":False}
        sib = {"cellAccessRelatedInfo":access,"cellSelectionInfo":{"q-RxLevMin":-65},
               "freqBandIndicator":band,"si-WindowLength":"ms10","systemInfoValueTag":0,
               "schedulingInfoList":[{"si-Periodicity":"rf8","sib-MappingInfo":[]}]}
        schema.set_val({"message":("c1",("systemInformationBlockType1",sib))})
        raw = schema.to_uper()
        out = Fields()
        assert decode(raw,len(raw),byref(out)) == 0
        assert (out.count,out.band,out.area,out.cell,out.barred,out.tdd)==(1,band,42,123,False,False)
        n=out.networks[0]
        assert (n.mcc,n.mnc,n.digits)==(1,1,len(mnc))
        assert decode(raw,3,byref(out)) != 0
        assert decode(bytes(len(raw)),len(raw),byref(out)) != 0
print("PASS 6 SIB1 prefixes and 12 negative controls, parser only")

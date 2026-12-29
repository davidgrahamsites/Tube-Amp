"""Package drawing addresses. Keep source choice separate from mechanical recipes."""
from pathlib import Path
import json
from hashlib import sha256
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
W=ROOT.parent
COMP=W.parents[0]/'component-selection'
OUT=HERE.parent/'evidence'
PROJECT=COMP.parents[1]
LOCAL={
 'MF0207':'Yageo-MF0','MFR':'Yageo-MFR','FMP':'Yageo-FMP','TY':'Tyohm-RN-official','PR':'Vishay-PR','BY':'Vishay-BY255P',
 'CD11':'CH-CD11AT2GM250F170T','FR':'manufacturer-excerpt','EZ':'Panasonic-EZPV-R9','NFA':'Samyoung-NFA','TRIM':'Bourns-3296',
 'DIP':'te-2199298-rev-a',
 **{p:p for p in ['KYET-KP104J2J1006','KYET-KP105J2J2002','KYET-KP223J2J1001','KYET-KP473J2J1001','KYET-KP684J2J1502',
 'KNSCHA-MEB104J63V82CB0236','KNSCHA-MEB105J63V82CB0235','KNSCHA-MPP105J2W10KN22605']}}
V='https://www.vishay.com/docs/'
T='https://www.ti.com/lit/ds/symlink/'
D='https://www.yageogroup.com/component-documentation/download/specsheet/'
Y='https://yageogroup.com/content/datasheet/asset/file/YAGEO-'
WEB={'HHV':Y+'HHV_DATASHEET','SQP':Y+'SQP_NSP_DATASHEET','MBB':V+'28766/mbxsma.pdf',
 'VR':V+'28907/vr25vr37vr68.pdf','AC03':V+'28730/ac_ac-at_ac-ni.pdf#page=10','PAC':'https://www.mouser.com/catalog/specsheets/pac.pdf#page=3',
 'EP':'https://www.te.com/en/product-7-2176614-3.html','BZX':V+'85604/bzx55.pdf','UF':V+'88755/uf4001.pdf',
 'DO41':'https://www.onsemi.com/pdf/datasheet/1n4001-d.pdf','DPAK':'https://www.st.com/resource/en/datasheet/stpst10h100sb.pdf#page=6',
 'SMA':'https://www.diodes.com/datasheet/download/B340LA.pdf','AO':'https://www.aosmd.com/sites/default/files/res/datasheets/AO3400A.pdf',
 'DSE':T+'tps3890.pdf','RHF':T+'tps2660.pdf','RPW':T+'lm7310.pdf','DAP':T+'tpa3128d2.pdf',
 'LT':'https://www.analog.com/media/en/technical-documentation/data-sheets/lt3086.pdf','PSA':'https://www.digikey.com/en/products/detail/justradios/PSA251F630V/25969068',
 'WIMA':'https://www.wima.de/wp-content/uploads/media/e_WIMA_MKS_2.pdf','K22':'https://datasheet.lcsc.com/lcsc/2302211830_KNSCHA-82CL0123_C5359304.pdf#page=2',
 'K2':'https://datasheet.lcsc.com/datasheet/pdf/fe8ce22493d5a958fc45c0f9c3442d0d.pdf?productCode=C47917108#page=4',
 'TDK':'https://product.tdk.com/en/search/capacitor/film/rfi_general/info?part_no=B32529C0155K189',
 'XGL':'https://www.coilcraft.com/getmedia/329fe97c-7311-4726-9bf3-37718f42b168/xgl6060.pdf',
 'ERA':'https://datasheet.octopart.com/ERA8AEB562V-Panasonic-datasheet-62287448.pdf#page=2',
 'PTFR':'https://atta.szlcsc.com/upload/public/pdf/source/20250401/FF0B2EF5B31106388F28E532ECCD4B84.pdf#page=3',
 'VH':'https://order.jst-mfg.com/InternetShop/app/pdf_show.php?kbn=1&key=eVH.pdf#page=3',
 'KK':'https://www.molex.com/en-us/products/part-detail/22232051','PC':'https://www.phoenixcontact.com/en-pc/products/pcb-header-pc-16-hc-2-g-1016-1716846',
 'MF4':'https://www.molex.com/en-us/products/part-detail/430450414','G5V':'https://omronfs.omron.com/en_US/ecb/products/pdf/en-g5v2.pdf',
 'RV24':'https://www.taiwanalpha.com/downloads?id=104&target=products#page=3',
 **{k:D+k for k in ['R76PI24704030J','R76PN32204030J','R76PN34705050J','R76QF0470DQ00J','R76QD0270DQ00J','C322C220JDG5TA']}}
WEB.update(YXJ='https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2024/11/C440827.pdf#page=2',
           NXK='https://xonstorage.z8.web.core.windows.net/pdf/samyoung_nxk25v3308115_apr22_xonlink.pdf#page=2',
           MXH='https://www.rubycon.co.jp/wp-content/uploads/catalog-aluminum/MXH.pdf#page=3')
WEB.update(L78='https://www.st.com/resource/en/datasheet/l78.pdf#page=33',NDE=T+'lm79.pdf#page=13',
           FQP='https://www.onsemi.com/download/data-sheet/pdf/fqp30n06l-d.pdf#page=8',
           WO='https://www.bourns.com/docs/product-datasheets/3296.pdf#page=1')
def home(p):
    return str(p.relative_to(PROJECT))
def digest(path):
    return sha256(path.read_bytes()).hexdigest()
def sources():
    drawings={p.stem:p for p in COMP.rglob('*.pdf')}
    paths={k:drawings[v]for k,v in LOCAL.items()}
    paths.update(case=ROOT/'can-parts/sources.json',UNI=COMP/'footprints/prepare_electric_footprints.py',pinout=ROOT/'build-review/evidence/contacts.csv',
        pot=ROOT/'board-fit/upright-inputs.json',socket=COMP/'socketing/socket-envelope.json',main=W/'revision-b/drawings/main_parts.py',
        carrier=W/'return-carrier/revision-k/evidence/identity.json')
    return {**{k:{'url':v} for k,v in WEB.items()},**{k:{'file':home(v),'sha256':digest(v)} for k,v in paths.items()}}
if __name__=='__main__':print(PROJECT,len(sources()))

// Only stop on the assigned plane. Leave a 0.6 mm reserve at split and outline edges.
static bool has_plane(const string &name,double x,double y){
    if(x<2.0||x>106.||y<2.||y>62.)return false;
    if((x<10.||x>98.)&&(y<10.||y>54.))return false;
    if(name=="GND"||name=="VP")return true;
    if(name=="V3"){
        return (x<80.9&&y<9.4)||(x<69.8&&y<22.65)||(x<27.&&y<25.15)||(x<14.35&&y<39.35);
    }
    if(name=="VA"){
        return (x<65.8&&y>41.16)||(x>16.16&&x<47.34&&y>27.)||(x>31.16&&x<47.34&&y>24.46);
    }
    throw runtime_error("Unexpected plane "+name);
}

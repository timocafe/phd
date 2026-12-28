%calcul des coefficient accomodation Ar 
% lecture du merveilleux fichier de data total

clear

FID1 = fopen('./debit5.dat','r');
FID2 = fopen('./debit3.dat','r');

FIDN1 = fopen('./Pren.txt','wt');
FIDN2 = fopen('./Goun.txt','wt');
FIDN3 = fopen('./1ern.txt','wt');
FIDN4 = fopen('./2ndn.txt','wt');

D      = 25.2*1.0e-6;
L      = 0.053;
muref  = 1.656*1.0e-5;
Aw     = 1.034;
W      = 0.74;
Tref   = 273.15;
R      = 297;
[MA]   = [FID1 FID2];

for i=1:2

[A] = fscanf(MA(i),'%lf',[8,inf]);

Q   = A(6,:)';
QT  = A(7,:)';
API = A(1,:)';
APO = A(2,:)'; 
Knm = A(5,:)';
T   = 295;

mu      = muref*(T./Tref).^W;
lambda  = Aw.*mu./((API+APO)/2).*sqrt(R.*T);


    
    switch i
        case 1     
            S1=(Q./((pi*D^4)./(8*mu.*T*R*L*16)))./((API-APO).*(API+APO)./2);
            ST1=(QT./((pi*D^4)./(8*mu.*T*R*L*16)))./((API-APO).*(API+APO)./2);           

            save = [Knm'; S1'];
            saveT = [Knm'; ST1']
            fprintf(FIDN1,'%.6f %.6f\n',save);
            fprintf(FIDN4,'%.6f %.6f\n',saveT);
        
        case 2
         
            S2=(Q./((pi*D^4)./(8*mu.*T*R*L*16)))./((API-APO).*(API+APO)./2);
            ST2=(QT./((pi*D^4)./(8*mu.*T*R*L*16)))./((API-APO).*(API+APO)./2);
            save = [Knm';S2']
            
            fprintf(FIDN2,'%.6f %.6f\n',save);

   end

end


fclose(FIDN1);
fclose(FIDN2);
fclose(FIDN3);
fclose(FIDN4);

